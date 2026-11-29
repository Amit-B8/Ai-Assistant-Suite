"""Provider/persona controls, document inputs, analytics, and local sessions."""
import hashlib
import io
from dataclasses import replace

import streamlit as st

from src.config import Settings
from src.core.presets import PRESETS
from src.services.analytics_service import analyze_document
from src.services.assistant_service import AssistantService
from src.services.document_service import DocumentError, load_document
from src.services.storage_service import StorageError, delete_session, list_sessions, load_session, save_session
from src.ui.state import K, clear_workspace, restore, set_document, snapshot, sync_context

PROVIDERS = {"demo": "Demo Mode (offline)", "ollama": "Ollama (local)",
             "openai_compatible": "OpenAI-compatible API"}


def provider_settings(base, provider):
    if provider == "demo":
        return replace(base, provider=provider, model="local-extractive", api_key="")
    url = base.base_url if provider == base.provider else (
        "http://localhost:11434" if provider == "ollama" else "https://api.openai.com/v1")
    return replace(base, provider=provider, base_url=url)


def render_saved_sessions(base):
    with st.expander("Saved sessions", expanded=False):
        st.caption("Saved locally on the machine running Streamlit. Includes document text; excludes API settings.")
        try:
            sessions = list_sessions()
            if not sessions:
                st.caption("No saved sessions yet.")
                return
            labels = {item["id"]: f"{item['label']} · {item['saved_at'][:19]} UTC · {item['id'][:6]}" for item in sessions}
            selected = st.selectbox("Saved workspace", list(labels), format_func=labels.get, key="ui_saved_session")
            load_col, delete_col = st.columns(2)
            if load_col.button("Load session"):
                payload = load_session(selected)
                workspace = payload["workspace"]
                restore(workspace, provider_settings(base, workspace["provider"]), selected)
                st.success(f"Loaded: {payload['label']}")
            if delete_col.button("Delete session"):
                delete_session(selected)
                st.session_state.ui_notice = "Deleted the saved session. Your open workspace is still available."
                st.rerun()
        except StorageError as exc:
            st.error(str(exc))


def render_inputs(settings):
    source_mode = st.radio("Document input", ["Upload file", "Paste text"], key="ui_input_mode")
    if source_mode == "Paste text":
        with st.form("ui_paste_form"):
            title = st.text_input("Document title", key="ui_paste_title")
            text = st.text_area("Paste your document", height=180, key="ui_pasted_text")
            submitted = st.form_submit_button("Load text")
        if submitted:
            clear_workspace()
            try:
                document = load_document(text=text, title=title)
                identity = hashlib.sha256((title + "\0" + text).encode()).hexdigest()
                set_document(document, settings, identity)
            except DocumentError as exc:
                st.error(str(exc))
    else:
        upload = st.file_uploader("Upload a document", type=["pdf", "txt", "md"], key="ui_upload")
        if upload is None:
            # Track removal, but retain explicitly loaded/saved workspaces until cleared.
            st.session_state.pop("ui_upload_token", None)
            return
        data = upload.getvalue()
        identity = hashlib.sha256(upload.name.encode() + b"\0" + data).hexdigest()
        if st.session_state.get("ui_upload_token") != identity:
            clear_workspace()
            try:
                document = load_document(io.BytesIO(data), filename=upload.name)
                set_document(document, settings, identity)
                st.session_state.ui_upload_token = identity
            except DocumentError as exc:
                st.error(str(exc))


def render_analytics(document):
    stats = analyze_document(document)
    st.subheader("Document overview")
    st.caption(f"{document.title} · {document.source_type}")
    st.metric("Pages" if document.source_type == "pdf" else "Sections", document.section_count)
    st.metric("Characters", f"{document.character_count:,}")
    st.metric("Chunks", len(st.session_state[K.CHUNKS]))
    st.metric("Words", stats["word_count"])
    st.metric("Reading time (minutes)", f"{stats['reading_time_minutes']:.2f}")
    st.metric("Average sentence length", f"{stats['average_sentence_length']:.2f}")
    st.caption("Key terms: " + (", ".join(stats["key_terms"]) or "No significant terms"))
    if document.source_type == "pdf":
        blank = sum(not page.text for page in document.pages)
        if blank:
            st.warning(f"{blank} page(s) have no extractable text and may need OCR.")


def render_sidebar():
    with st.sidebar:
        st.header("Your workspace")
        if notice := st.session_state.pop("ui_notice", None):
            st.success(notice)
        try:
            base = Settings.from_env()
        except ValueError as exc:
            st.warning(f"Environment configuration needs attention: {exc} Demo Mode is available.")
            base = Settings(provider="demo")
        # Loading runs before provider/persona widgets are created so their values can be restored.
        render_saved_sessions(base)
        provider = st.selectbox("Provider", list(PROVIDERS), format_func=PROVIDERS.get, key="ui_provider")
        persona = st.selectbox("Assistant persona", list(PRESETS), key="ui_persona")
        st.caption("Changing provider or persona starts fresh results for the loaded document.")
        settings = provider_settings(base, provider)
        st.caption(f"Model: {settings.model}")
        if provider == "demo":
            st.info("Demo Mode: deterministic excerpts and practice activities from your document. No API calls.")
        elif provider == "openai_compatible":
            st.caption("Generation sends excerpts to your configured API. Set its model and credentials in .env.")
        render_inputs(settings)
        sync_context(settings, persona)
        if st.button("Clear workspace"):
            clear_workspace()
        if K.DOCUMENT not in st.session_state:
            return None
        document = st.session_state[K.DOCUMENT]
        render_analytics(document)
        label = st.text_input("Session name", key="ui_session_name", placeholder=document.title)
        if st.button("Save session"):
            try:
                save_session(snapshot(), label)
                st.session_state.ui_notice = "Session saved locally. Open Saved sessions to reload it."
                st.rerun()
            except StorageError as exc:
                st.error(str(exc))
    return AssistantService(settings=settings, persona=persona), st.session_state[K.CHUNKS]
