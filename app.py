"""Streamlit entry point: run with `python -m streamlit run app.py`."""
import hashlib
import io

import streamlit as st

from src.config import Settings
from src.services.assistant_service import AssistantService
from src.services.chunking_service import chunk_document
from src.services.export_service import (
    flashcards_to_csv, flashcards_to_json, quiz_to_json, summary_to_markdown,
)
from src.services.llm_service import LLMError
from src.services.pdf_service import PDFError, extract_document


def clear_document():
    for key in list(st.session_state):
        if key.startswith("study_"):
            del st.session_state[key]


def render_app():
    st.set_page_config(page_title="Study & Document Assistant", page_icon="📚", layout="wide")
    st.title("Study & Document Assistant")
    st.caption("Turn your reading into clear summaries, practice questions, and lasting knowledge.")
    try:
        settings = Settings.from_env()
    except ValueError as exc:
        st.error(f"Configuration error: {exc}")
        st.stop()
    assistant = AssistantService(settings=settings)
    # Configuration changes also invalidate answers generated under old settings.
    config_key = hashlib.sha256(repr(settings).encode()).hexdigest()
    with st.sidebar:
        st.header("Your document")
        upload = st.file_uploader("Upload a PDF", type=["pdf"])
        st.caption(f"Provider: {settings.provider}")
        st.caption(f"Model: {settings.model}")
        if settings.provider == "openai_compatible":
            st.caption("Generating sends document excerpts to your configured cloud provider.")

    if upload is None:
        clear_document()
        st.info("Upload a text-based PDF to start studying.")
        st.stop()
    data = upload.getvalue()
    document_key = hashlib.sha256(data + upload.name.encode() + config_key.encode()).hexdigest()
    if st.session_state.get("study_document_key") != document_key:
        clear_document()
        try:
            with st.spinner("Reading your PDF…"):
                source = io.BytesIO(data)
                source.name = upload.name
                document = extract_document(source)
                chunks = chunk_document(document, settings.chunk_size, settings.chunk_overlap)
            st.session_state.update(study_document_key=document_key, study_document=document,
                                    study_chunks=chunks, study_history=[])
        except PDFError as exc:
            st.error(str(exc))
            st.stop()
    document = st.session_state.study_document
    chunks = st.session_state.study_chunks
    with st.sidebar:
        st.metric("Pages", document.page_count)
        st.metric("Characters", f"{document.character_count:,}")
        st.metric("Chunks", len(chunks))
        st.caption(document.name)
        blank_pages = sum(not page.text for page in document.pages)
        if blank_pages:
            st.warning(f"{blank_pages} page(s) have no extractable text and may need OCR.")

    summary_tab, quiz_tab, cards_tab, chat_tab = st.tabs(
        ["Summary", "Interactive Quiz", "Flashcards", "Ask the PDF"])
    with summary_tab:
        mode = st.selectbox("Summary mode", ["brief", "detailed", "bullet_points"],
                             format_func=lambda value: value.replace("_", " ").title(), key="mode")
        if st.button("Generate summary", type="primary"):
            try:
                with st.spinner("Summarizing every document chunk…"):
                    result = assistant.summarize(chunks, mode)
                st.session_state.study_summary = result
                st.session_state.study_summary_mode = mode
            except (LLMError, ValueError) as exc:
                st.error(str(exc))
        if "study_summary" in st.session_state:
            st.caption(f"Generated mode: {st.session_state.study_summary_mode.replace('_', ' ')}")
            st.markdown(st.session_state.study_summary)
            st.download_button("Download Markdown", summary_to_markdown(st.session_state.study_summary),
                               "summary.md", "text/markdown")
    with quiz_tab:
        count = st.number_input("Number of questions", min_value=1, max_value=50, value=5, key="quiz_count")
        if st.button("Generate quiz", type="primary"):
            try:
                with st.spinner("Preparing your practice quiz…"):
                    questions = assistant.generate_quiz(chunks, int(count))
                # Versioned widget keys prevent old selections from leaking into a new quiz.
                st.session_state.study_quiz_version = st.session_state.get("study_quiz_version", 0) + 1
                st.session_state.study_quiz = questions
                st.session_state.pop("study_quiz_answers", None)
            except (LLMError, ValueError) as exc:
                st.error(str(exc))
        if "study_quiz" in st.session_state:
            questions = st.session_state.study_quiz
            version = st.session_state.study_quiz_version
            with st.form(f"study_quiz_form_{version}"):
                answers = [st.radio(f"{i + 1}. {q['question']}", q["options"], index=None,
                           key=f"study_answer_{version}_{i}") for i, q in enumerate(questions)]
                if st.form_submit_button("Submit answers"):
                    if any(answer is None for answer in answers):
                        st.warning("Answer every question before submitting.")
                    else:
                        st.session_state.study_quiz_answers = answers
            if "study_quiz_answers" in st.session_state:
                submitted = st.session_state.study_quiz_answers
                score = sum(answer == q["answer"] for answer, q in zip(submitted, questions))
                st.success(f"Score: {score}/{len(questions)} ({score / len(questions):.0%})")
                for index, (answer, question) in enumerate(zip(submitted, questions), 1):
                    with st.expander(f"Question {index}: {'Correct' if answer == question['answer'] else 'Review'}"):
                        st.write(f"Your answer: {answer}")
                        st.write(f"Correct answer: {question['answer']}")
                        st.write(question["explanation"])
            st.download_button("Download quiz JSON", quiz_to_json(questions), "quiz.json", "application/json")
    with cards_tab:
        count = st.number_input("Number of flashcards", min_value=1, max_value=50, value=10, key="card_count")
        if st.button("Generate flashcards", type="primary"):
            try:
                with st.spinner("Building your flashcards…"):
                    cards = assistant.generate_flashcards(chunks, int(count))
                st.session_state.study_cards = cards
                st.session_state.study_card_index = 0
                st.session_state.study_card_revealed = False
            except (LLMError, ValueError) as exc:
                st.error(str(exc))
        if "study_cards" in st.session_state:
            cards = st.session_state.study_cards
            index = st.session_state.study_card_index
            left, middle, right = st.columns([1, 2, 1])
            if left.button("Previous", disabled=index == 0):
                st.session_state.study_card_index -= 1
                st.session_state.study_card_revealed = False
                st.rerun()
            middle.caption(f"Card {index + 1} of {len(cards)}")
            if right.button("Next", disabled=index == len(cards) - 1):
                st.session_state.study_card_index += 1
                st.session_state.study_card_revealed = False
                st.rerun()
            with st.container(border=True):
                st.subheader(cards[index]["front"])
                if st.button("Hide answer" if st.session_state.study_card_revealed else "Reveal answer"):
                    st.session_state.study_card_revealed = not st.session_state.study_card_revealed
                    st.rerun()
                if st.session_state.study_card_revealed:
                    st.markdown(cards[index]["back"])
            csv_col, json_col = st.columns(2)
            csv_col.download_button("Download Anki CSV", flashcards_to_csv(cards), "flashcards.csv", "text/csv")
            json_col.download_button("Download flashcards JSON", flashcards_to_json(cards),
                                     "flashcards.json", "application/json")
    with chat_tab:
        st.caption("Ask self-contained questions using terms from the PDF. Answers include source pages.")
        for message in st.session_state.study_history:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])
                if message.get("pages"):
                    st.caption("Source pages: " + ", ".join(map(str, message["pages"])))
        if question := st.chat_input("Ask a question about your PDF"):
            st.session_state.study_history.append({"role": "user", "content": question})
            with st.chat_message("user"):
                st.markdown(question)
            with st.chat_message("assistant"):
                try:
                    with st.spinner("Finding relevant passages…"):
                        result = assistant.answer_question(chunks, question)
                    st.markdown(result["answer"])
                    if result["pages"]:
                        st.caption("Source pages: " + ", ".join(map(str, result["pages"])))
                    st.session_state.study_history.append({"role": "assistant", "content": result["answer"],
                                                            "pages": result["pages"]})
                except (LLMError, ValueError) as exc:
                    st.error(str(exc))


if __name__ == "__main__":
    render_app()
