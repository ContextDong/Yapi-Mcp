import json
from pathlib import Path

from yapi_mcp.session import clear_session, load_session, save_session, session_path


def test_save_and_load_session(monkeypatch, tmp_path: Path):
    path = tmp_path / "session.json"
    monkeypatch.setenv("YAPI_SESSION_FILE", str(path))
    clear_session()
    saved = save_session(
        base_url="https://yapi.example.com",
        yapi_token="tok",
        yapi_uid=42,
    )
    assert saved.yapi_uid == 42
    assert path.is_file()
    loaded = load_session("https://yapi.example.com")
    assert loaded is not None
    assert loaded.yapi_token == "tok"
    assert loaded.yapi_uid == 42
    assert load_session("https://other.example.com") is None
    clear_session()
    assert not path.exists()


def test_session_public_dict(monkeypatch, tmp_path: Path):
    path = tmp_path / "session.json"
    monkeypatch.setenv("YAPI_SESSION_FILE", str(path))
    session = save_session(base_url="https://yapi.example.com", yapi_token="tok", yapi_uid=1)
    pub = session.public_dict()
    assert pub["has_session"] is True
    assert "yapi_token" not in pub
    assert "tok" not in json.dumps(pub)
