"""Versioned local workspaces with validated JSON and atomic writes."""
import json
import os
import re
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

from src.config import BASE_DIR
from src.core.presets import get_preset
from src.services.document_service import document_from_dict, document_to_dict

SESSIONS_DIR = BASE_DIR / "data" / "sessions"
RESULT_FIELDS = frozenset({"summary", "summary_mode", "quiz", "quiz_answers", "cards",
                           "card_index", "card_revealed", "history"})


class StorageError(ValueError):
    """A session cannot be saved, read, or deleted."""


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def validate_workspace(workspace):
    if not isinstance(workspace, dict) or set(workspace) != {"document", "persona", "provider", "results"}:
        raise StorageError("Invalid workspace fields.")
    try:
        document = document_from_dict(workspace["document"])
        get_preset(workspace["persona"])
    except ValueError as exc:
        raise StorageError(str(exc)) from exc
    if not isinstance(workspace["provider"], str) or workspace["provider"] not in {"demo", "ollama", "openai_compatible"}:
        raise StorageError("Invalid saved provider.")
    results = workspace["results"]
    if not isinstance(results, dict) or set(results) - RESULT_FIELDS:
        raise StorageError("Invalid workspace results.")
    if "summary" in results and not _text(results["summary"]):
        raise StorageError("Invalid saved summary.")
    if ("summary" in results) != ("summary_mode" in results):
        raise StorageError("Saved summaries require their generated mode.")
    if "summary_mode" in results and (not isinstance(results["summary_mode"], str) or results["summary_mode"] not in {"brief", "detailed", "bullet_points"}):
        raise StorageError("Invalid saved summary mode.")
    quiz, cards = results.get("quiz", []), results.get("cards", [])
    for field, items in (("quiz", quiz), ("cards", cards)):
        if not isinstance(items, list) or len(items) > 50 or (field in results and not items):
            raise StorageError(f"Invalid saved {field} count.")
        for item in items:
            if not isinstance(item, dict):
                raise StorageError(f"Invalid saved {field} item.")
            if field == "cards":
                valid = set(item) == {"front", "back"} and all(_text(item.get(key)) for key in ("front", "back"))
            else:
                options = item.get("options")
                valid = (set(item) == {"question", "options", "answer", "explanation"}
                         and all(_text(item.get(key)) for key in ("question", "answer", "explanation"))
                         and isinstance(options, list) and len(options) == 4 and all(_text(o) for o in options)
                         and len(set(options)) == 4 and item["answer"] in options)
            if not valid:
                raise StorageError(f"Invalid saved {field} schema.")
    if "quiz_answers" in results:
        answers = results["quiz_answers"]
        if (not quiz or not isinstance(answers, list) or len(answers) != len(quiz)
            or any(answer not in question["options"] for answer, question in zip(answers, quiz))):
            raise StorageError("Invalid saved quiz selections.")
    index = results.get("card_index", 0)
    if type(index) is not int or not 0 <= index < max(len(cards), 1):
        raise StorageError("Invalid saved flashcard index.")
    if type(results.get("card_revealed", False)) is not bool:
        raise StorageError("Invalid saved flashcard reveal state.")
    history = results.get("history", [])
    if not isinstance(history, list):
        raise StorageError("Invalid saved chat history.")
    for message in history:
        if (not isinstance(message, dict) or set(message) - {"role", "content", "pages"}
            or not isinstance(message.get("role"), str) or message["role"] not in {"user", "assistant"} or not _text(message.get("content"))
            or not isinstance(message.get("pages", []), list)
            or any(type(p) is not int or not 1 <= p <= document.page_count for p in message.get("pages", []))):
            raise StorageError("Invalid saved chat message.")
    return {**workspace, "document": document_to_dict(document)}


def _path(session_id, directory):
    if not isinstance(session_id, str) or not re.fullmatch(r"[0-9a-f]{32}", session_id):
        raise StorageError("Invalid session identifier.")
    path = Path(directory if directory is not None else SESSIONS_DIR) / f"{session_id}.json"
    if path.is_symlink():
        raise StorageError("Session files cannot be symbolic links.")
    return path


def save_session(workspace: dict, label="", *, directory=None) -> str:
    workspace = validate_workspace(workspace)
    if not isinstance(label, str):
        raise StorageError("Session name must be text.")
    session_id = uuid.uuid4().hex
    path = _path(session_id, directory)
    payload = {"version": 1, "id": session_id, "label": label.strip() or workspace["document"]["title"],
               "saved_at": datetime.now(timezone.utc).isoformat(), "workspace": workspace}
    temporary = None
    try:
        encoded = json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False)
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=".session_", suffix=".tmp", delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except (OSError, TypeError, ValueError) as exc:
        raise StorageError("Could not save the local session.") from exc
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return session_id


def load_session(session_id: str, *, directory=None) -> dict:
    path = _path(session_id, directory)
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if (not isinstance(payload, dict) or type(payload.get("version")) is not int or payload["version"] != 1
            or payload.get("id") != session_id or not _text(payload.get("label"))
            or not isinstance(payload.get("saved_at"), str)):
            raise StorageError("Invalid or unsupported saved session.")
        datetime.fromisoformat(payload["saved_at"])
        payload["workspace"] = validate_workspace(payload.get("workspace"))
        return payload
    except StorageError:
        raise
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise StorageError("Could not read this session. It may be missing or damaged.") from exc


def list_sessions(*, directory=None) -> list[dict]:
    folder = Path(directory if directory is not None else SESSIONS_DIR)
    try:
        result = []
        for path in folder.glob("*.json"):
            try:
                payload = load_session(path.stem, directory=folder)
                result.append({key: payload[key] for key in ("id", "label", "saved_at")})
            except StorageError:
                continue  # A damaged file must not prevent using other workspaces.
        return sorted(result, key=lambda item: (item["saved_at"], item["id"]), reverse=True)
    except OSError as exc:
        raise StorageError("Could not list local sessions.") from exc


def delete_session(session_id: str, *, directory=None):
    path = _path(session_id, directory)
    try:
        path.unlink()
    except OSError as exc:
        raise StorageError("Could not delete this local session.") from exc
