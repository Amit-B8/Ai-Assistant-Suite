"""Compatibility entry point for scripts using the original quiz engine."""
from src.services.assistant_service import AssistantService
from src.services.chunking_service import Chunk, chunk_text
from src.services.export_service import quiz_to_json


def generate_quiz_from_text(text: str):
    assistant = AssistantService()
    chunks = [Chunk(part, ()) for part in chunk_text(
        text, assistant.settings.chunk_size, assistant.settings.chunk_overlap)]
    quiz = assistant.generate_quiz(chunks, 3)
    return quiz, quiz_to_json(quiz)
