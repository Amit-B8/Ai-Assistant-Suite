"""Workspace keys and transitions. Widget preferences live outside document state."""

from src.services.chunking_service import chunk_document
from src.services.document_service import document_from_dict, document_to_dict


def _session_state():
    import streamlit as st
    return st.session_state


class K:
    DOCUMENT = "study_document"
    DOCUMENT_KEY = "study_document_key"
    CHUNKS = "study_chunks"
    CONTEXT = "study_context"
    SUMMARY = "study_summary"
    SUMMARY_MODE = "study_summary_mode"
    QUIZ = "study_quiz"
    QUIZ_VERSION = "study_quiz_version"
    QUIZ_ANSWERS = "study_quiz_answers"
    CARDS = "study_cards"
    CARD_INDEX = "study_card_index"
    CARD_REVEALED = "study_card_revealed"
    HISTORY = "study_history"


RESULT_KEYS = {name: getattr(K, name.upper()) for name in
               ("summary", "summary_mode", "quiz", "quiz_answers", "cards", "card_index", "card_revealed", "history")}


def initialize():
    session = _session_state()
    for key, value in {K.HISTORY: [], K.QUIZ_VERSION: 0, K.CARD_INDEX: 0, K.CARD_REVEALED: False,
                       "ui_provider": "demo", "ui_persona": "General Reader",
                       "ui_paste_title": "Pasted text", "quiz_count": 5, "card_count": 10}.items():
        session.setdefault(key, value)


def answer_key(version, index):
    return f"study_answer_{version}_{index}"


def quiz_form_key(version):
    return f"study_quiz_form_{version}"


def clear_results():
    session = _session_state()
    for key in list(session):
        if key in RESULT_KEYS.values() or key.startswith("study_answer_"):
            del session[key]
    initialize()


def clear_workspace():
    session = _session_state()
    clear_results()
    for key in (K.DOCUMENT, K.DOCUMENT_KEY, K.CHUNKS, K.CONTEXT):
        session.pop(key, None)


def set_document(document, settings, identity):
    session = _session_state()
    clear_workspace()
    session[K.DOCUMENT] = document
    session[K.DOCUMENT_KEY] = identity
    session[K.CHUNKS] = chunk_document(document, settings.chunk_size, settings.chunk_overlap)


def sync_context(settings, persona):
    session = _session_state()
    # No credentials enter snapshots. This signature only controls result invalidation.
    context = (settings.provider, settings.model, settings.base_url, settings.chunk_size,
               settings.chunk_overlap, settings.retrieval_top_k, persona)
    previous = session.get(K.CONTEXT)
    if previous is not None and previous != context:
        clear_results()
    if K.DOCUMENT in session and (previous != context or K.CHUNKS not in session):
        session[K.CHUNKS] = chunk_document(session[K.DOCUMENT], settings.chunk_size, settings.chunk_overlap)
    session[K.CONTEXT] = context


def snapshot():
    session = _session_state()
    return {"document": document_to_dict(session[K.DOCUMENT]),
            "persona": session.ui_persona, "provider": session.ui_provider,
            "results": {name: session[key] for name, key in RESULT_KEYS.items() if key in session}}


def restore(workspace, settings, identity):
    session = _session_state()
    session.ui_provider = workspace["provider"]
    session.ui_persona = workspace["persona"]
    set_document(document_from_dict(workspace["document"]), settings, identity)
    sync_context(settings, workspace["persona"])
    for name, value in workspace["results"].items():
        session[RESULT_KEYS[name]] = value
    results = workspace["results"]
    if "summary_mode" in results:
        session["mode"] = results["summary_mode"]
    if "quiz" in results:
        session["quiz_count"] = len(results["quiz"])
    if "cards" in results:
        session["card_count"] = len(results["cards"])
    document = session[K.DOCUMENT]
    if document.source_type == "text":
        session.ui_input_mode = "Paste text"
        session.ui_paste_title = document.title
        session.ui_pasted_text = document.text
    session[K.QUIZ_VERSION] += 1
    for index, answer in enumerate(workspace["results"].get("quiz_answers", [])):
        session[answer_key(session[K.QUIZ_VERSION], index)] = answer
