import json
import pytest
from src.services.document_service import document_to_dict, load_document
from src.services.storage_service import StorageError, delete_session, list_sessions, load_session, save_session


@pytest.fixture
def workspace():
    return {"document": document_to_dict(load_document(text="Maya owns testing.", title="Notes")),
            "provider": "demo", "persona": "Professional", "results": {
                "summary": "Maya owns testing.", "summary_mode": "brief",
                "quiz": [{"question": "Who?", "options": ["Maya", "A", "B", "C"],
                          "answer": "Maya", "explanation": "Maya owns testing."}],
                "quiz_answers": ["Maya"], "cards": [{"front": "Owner?", "back": "Maya"}],
                "card_index": 0, "card_revealed": True,
                "history": [{"role": "user", "content": "Who owns testing?"},
                            {"role": "assistant", "content": "Maya [Page 1].", "pages": [1]}]}}


def test_complete_round_trip_and_delete(tmp_path, workspace):
    assert list_sessions(directory=tmp_path) == []
    session_id = save_session(workspace, "My workspace", directory=tmp_path)
    payload = load_session(session_id, directory=tmp_path)
    assert payload["workspace"] == workspace
    assert payload["label"] == "My workspace" and payload["version"] == 1
    assert list_sessions(directory=tmp_path)[0]["id"] == session_id
    assert not list(tmp_path.glob("*.tmp"))
    delete_session(session_id, directory=tmp_path)
    assert list_sessions(directory=tmp_path) == []


def test_folder_created_default_label_unicode_and_safe_filename(tmp_path, workspace):
    folder = tmp_path / "nested" / "sessions"
    session_id = save_session(workspace, "../../café", directory=folder)
    assert [file.name for file in folder.iterdir()] == [f"{session_id}.json"]
    assert load_session(session_id, directory=folder)["label"] == "../../café"
    default_id = save_session(workspace, directory=folder)
    assert load_session(default_id, directory=folder)["label"] == "Notes"


@pytest.mark.parametrize("identifier", ["../escape", "x" * 32, "a" * 31, "", None])
def test_path_traversal_rejected(tmp_path, identifier):
    for operation in (load_session, delete_session):
        with pytest.raises(StorageError, match="identifier"):
            operation(identifier, directory=tmp_path)


def test_damaged_files_do_not_hide_good_sessions(tmp_path, workspace):
    session_id = save_session(workspace, directory=tmp_path)
    (tmp_path / ("a" * 32 + ".json")).write_text("broken", encoding="utf-8")
    (tmp_path / "unrelated.json").write_text("{}", encoding="utf-8")
    assert [item["id"] for item in list_sessions(directory=tmp_path)] == [session_id]


@pytest.mark.parametrize("mutation", [{"version": 2}, {"version": True}, {"id": "wrong"},
    {"saved_at": "bad"}, {"workspace": {}}, {"label": ""}])
def test_invalid_saved_file(tmp_path, workspace, mutation):
    session_id = save_session(workspace, directory=tmp_path)
    path = tmp_path / f"{session_id}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data.update(mutation)
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(StorageError):
        load_session(session_id, directory=tmp_path)


@pytest.mark.parametrize("changes", [{"provider": []}, {"persona": "wrong"}, {"api_key": "secret"},
    {"document": {}}, {"results": []}])
def test_invalid_workspace(tmp_path, workspace, changes):
    workspace.update(changes)
    with pytest.raises(StorageError):
        save_session(workspace, directory=tmp_path)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("changes", [
    {"summary": ""}, {"summary_mode": []}, {"summary_mode": "unknown"},
    {"quiz": []}, {"quiz_answers": ["wrong"]}, {"cards": [{"front": "", "back": "x"}]},
    {"card_index": True}, {"card_index": 1}, {"card_revealed": "yes"},
    {"history": [{"role": [], "content": "x"}]},
    {"history": [{"role": "assistant", "content": "x", "pages": [99]}]},
    {"LLM_API_KEY": "do-not-save"},
])
def test_invalid_results_never_written(tmp_path, workspace, changes):
    workspace["results"].update(changes)
    with pytest.raises(StorageError):
        save_session(workspace, directory=tmp_path)
    assert not list(tmp_path.iterdir())


def test_failed_atomic_write_cleans_up(tmp_path, workspace, monkeypatch):
    def fail(*args):
        raise OSError("disk failure")
    monkeypatch.setattr("src.services.storage_service.os.replace", fail)
    with pytest.raises(StorageError, match="save"):
        save_session(workspace, directory=tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_missing_session(tmp_path):
    for operation in (load_session, delete_session):
        with pytest.raises(StorageError):
            operation("a" * 32, directory=tmp_path)


def test_empty_results_are_valid(tmp_path, workspace):
    workspace["results"] = {}
    session_id = save_session(workspace, directory=tmp_path)
    assert load_session(session_id, directory=tmp_path)["workspace"]["results"] == {}
