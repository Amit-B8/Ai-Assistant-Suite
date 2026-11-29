"""Compose the document UI; import Streamlit only when rendering."""


def render_app():
    import streamlit as st
    from src.ui.sidebar import render_sidebar
    from src.ui.state import initialize
    from src.ui.tabs import render_chat, render_flashcards, render_quiz, render_summary

    st.set_page_config(page_title="Document Assistant", page_icon="📚", layout="wide")
    st.title("Document Assistant")
    st.caption("Understand notes, articles, reports, and study material. Try Demo Mode without external setup.")
    initialize()
    context = render_sidebar()
    if context is None:
        st.info("Upload a PDF, TXT, or Markdown file, paste text, or load a saved session to begin.")
        return
    assistant, chunks = context
    names = ["Summary", "Interactive Quiz", "Flashcards", "Ask the Document"]
    renderers = [render_summary, render_quiz, render_flashcards, render_chat]
    for tab, renderer in zip(st.tabs(names), renderers):
        with tab:
            renderer(assistant, chunks)
