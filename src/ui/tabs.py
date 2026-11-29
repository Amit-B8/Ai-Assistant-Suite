"""Independent render functions for each document workflow."""
import streamlit as st
from src.services.export_service import (
    flashcards_to_csv, flashcards_to_json, quiz_to_json, summary_to_markdown,
)
from src.services.llm_service import LLMError
from src.ui.state import K, answer_key, quiz_form_key


def render_summary(assistant, chunks):
    mode = st.selectbox("Summary mode", ["brief", "detailed", "bullet_points"],
                         format_func=lambda value: value.replace("_", " ").title(), key="mode")
    if st.button("Generate summary", type="primary"):
        try:
            with st.spinner("Summarizing every document chunk…"):
                result = assistant.summarize(chunks, mode)
            st.session_state[K.SUMMARY] = result
            st.session_state[K.SUMMARY_MODE] = mode
        except (LLMError, ValueError) as exc:
            st.error(str(exc))
    if K.SUMMARY in st.session_state:
        st.caption(f"Generated mode: {st.session_state[K.SUMMARY_MODE].replace('_', ' ')}")
        st.markdown(st.session_state[K.SUMMARY])
        st.download_button("Download Markdown", summary_to_markdown(st.session_state[K.SUMMARY]),
                           "summary.md", "text/markdown")


def render_quiz(assistant, chunks):
    count = st.number_input("Number of questions", min_value=1, max_value=50, key="quiz_count")
    if st.button("Generate quiz", type="primary"):
        try:
            with st.spinner("Preparing your practice quiz…"):
                questions = assistant.generate_quiz(chunks, int(count))
            # Versioned widget keys prevent old selections from leaking into a new quiz.
            st.session_state[K.QUIZ_VERSION] = st.session_state.get(K.QUIZ_VERSION, 0) + 1
            st.session_state[K.QUIZ] = questions
            st.session_state.pop(K.QUIZ_ANSWERS, None)
        except (LLMError, ValueError) as exc:
            st.error(str(exc))
    if K.QUIZ in st.session_state:
        questions = st.session_state[K.QUIZ]
        version = st.session_state[K.QUIZ_VERSION]
        with st.form(quiz_form_key(version)):
            answers = [st.radio(f"{i + 1}. {q['question']}", q["options"], index=None,
                       key=answer_key(version, i)) for i, q in enumerate(questions)]
            if st.form_submit_button("Submit answers"):
                if any(answer is None for answer in answers):
                    st.warning("Answer every question before submitting.")
                else:
                    st.session_state[K.QUIZ_ANSWERS] = answers
        if K.QUIZ_ANSWERS in st.session_state:
            submitted = st.session_state[K.QUIZ_ANSWERS]
            score = sum(answer == q["answer"] for answer, q in zip(submitted, questions))
            st.success(f"Score: {score}/{len(questions)} ({score / len(questions):.0%})")
            for index, (answer, question) in enumerate(zip(submitted, questions), 1):
                with st.expander(f"Question {index}: {'Correct' if answer == question['answer'] else 'Review'}"):
                    st.write(f"Your answer: {answer}")
                    st.write(f"Correct answer: {question['answer']}")
                    st.write(question["explanation"])
        st.download_button("Download quiz JSON", quiz_to_json(questions), "quiz.json", "application/json")


def render_flashcards(assistant, chunks):
    count = st.number_input("Number of flashcards", min_value=1, max_value=50, key="card_count")
    if st.button("Generate flashcards", type="primary"):
        try:
            with st.spinner("Building your flashcards…"):
                cards = assistant.generate_flashcards(chunks, int(count))
            st.session_state[K.CARDS] = cards
            st.session_state[K.CARD_INDEX] = 0
            st.session_state[K.CARD_REVEALED] = False
        except (LLMError, ValueError) as exc:
            st.error(str(exc))
    if K.CARDS in st.session_state:
        cards = st.session_state[K.CARDS]
        index = st.session_state[K.CARD_INDEX]
        left, middle, right = st.columns([1, 2, 1])
        if left.button("Previous", disabled=index == 0):
            st.session_state[K.CARD_INDEX] -= 1
            st.session_state[K.CARD_REVEALED] = False
            st.rerun()
        middle.caption(f"Card {index + 1} of {len(cards)}")
        if right.button("Next", disabled=index == len(cards) - 1):
            st.session_state[K.CARD_INDEX] += 1
            st.session_state[K.CARD_REVEALED] = False
            st.rerun()
        with st.container(border=True):
            st.subheader(cards[index]["front"])
            if st.button("Hide answer" if st.session_state[K.CARD_REVEALED] else "Reveal answer"):
                st.session_state[K.CARD_REVEALED] = not st.session_state[K.CARD_REVEALED]
                st.rerun()
            if st.session_state[K.CARD_REVEALED]:
                st.markdown(cards[index]["back"])
        csv_col, json_col = st.columns(2)
        csv_col.download_button("Download Anki CSV", flashcards_to_csv(cards), "flashcards.csv", "text/csv")
        json_col.download_button("Download flashcards JSON", flashcards_to_json(cards),
                                 "flashcards.json", "application/json")


def render_chat(assistant, chunks):
    st.caption("Ask self-contained questions using document terms. Sources refer to PDF pages or text sections.")
    for message in st.session_state[K.HISTORY]:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message.get("pages"):
                st.caption("Source pages/sections: " + ", ".join(map(str, message["pages"])))
    if question := st.chat_input("Ask a question about your document"):
        st.session_state[K.HISTORY].append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            try:
                with st.spinner("Finding relevant passages…"):
                    result = assistant.answer_question(chunks, question)
                st.markdown(result["answer"])
                if result["pages"]:
                    st.caption("Source pages/sections: " + ", ".join(map(str, result["pages"])))
                st.session_state[K.HISTORY].append({"role": "assistant", "content": result["answer"],
                                                        "pages": result["pages"]})
            except (LLMError, ValueError) as exc:
                st.error(str(exc))
