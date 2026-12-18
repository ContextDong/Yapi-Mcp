import json
from pathlib import Path

import pytest

from yapi_mcp.client import YapiClient
from yapi_mcp.config import config_file_path, merge_token_pool
from yapi_mcp.server import yapi_sync_project_tokens


def _write_config(tmp_path: Path, cfg: dict) -> Path:
    path = tmp_path / ".yapi-mcp.json"
    path.write_text(json.dumps(cfg), encoding="utf-8")
    return path


class _FakeClient:
    auth_mode = "session"
    base_url = "https://yapi.example.com"

    def list_groups(self):
        return [{"_id": 1, "group_name": "g1"}, {"_id": 2, "group_name": "g2"}]

    def list_projects(self, group_id, *, limit=500):
        return [
            {"_id": 7, "name": "p7"},
            {"_id": 7, "name": "dup"},
            {"_id": 8, "name": "p8"},
        ] if group_id == 1 else [{"_id": 9, "name": "p9"}]

    def get_project_token(self, project_id):
        return f"tok-{project_id}"


class _FakeOpenClient:
    def __init__(self, client):
        self.client = client

    def __enter__(self):
        return self.client, None

    def __exit__(self, *args):
        return False


@pytest.fixture()
def fake_open_client(monkeypatch):
    monkeypatch.setattr(
        "yapi_mcp.server.open_client", lambda **kwargs: _FakeOpenClient(_FakeClient())
    )


def test_config_file_path_explicit_env(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("YAPI_MCP_CONFIG", str(tmp_path / "missing.json"))
    assert config_file_path() == tmp_path / "missing.json"


def test_config_file_path_cwd_file(monkeypatch, tmp_path: Path):
    monkeypatch.delenv("YAPI_MCP_CONFIG", raising=False)
    monkeypatch.chdir(tmp_path)
    assert config_file_path() is None
    _write_config(tmp_path, {})
    assert config_file_path() == tmp_path / ".yapi-mcp.json"


def test_merge_token_pool_adds_and_updates(tmp_path: Path):
    path = _write_config(
        tmp_path,
        {"base_url": "https://x.example.com", "tokens": {"7": "old", "99": "keep"}},
    )
    summary = merge_token_pool(path, {"7": "new", "8": "tok-8"})
    assert summary == {"pool_size": 3, "updated": 2, "added": 1}
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["tokens"] == {"7": "new", "8": "tok-8", "99": "keep"}
    assert data["base_url"] == "https://x.example.com"
    assert not path.with_name(".yapi-mcp.json.tmp").exists()


def test_merge_token_pool_rejects_non_dict_tokens(tmp_path: Path):
    path = _write_config(tmp_path, {"tokens": ["bad"]})
    with pytest.raises(ValueError):
        merge_token_pool(path, {"7": "tok"})


def test_client_list_shapes(monkeypatch):
    client = YapiClient.__new__(YapiClient)
    monkeypatch.setattr(
        client,
        "_get",
        lambda path, params=None: (
            [{"_id": 5}]
            if path == "/api/group/list"
            else {"list": [{"_id": 7, "name": "p"}]}
        ),
    )
    assert client.list_groups() == [{"_id": 5}]
    assert client.list_projects(1) == [{"_id": 7, "name": "p"}]
    monkeypatch.setattr(client, "_get", lambda path, params=None: None)
    assert client.list_projects(1) == []
    monkeypatch.setattr(client, "_get", lambda path, params=None: "unexpected")
    assert client.list_projects(1) == []


def test_sync_dry_run_does_not_write(monkeypatch, tmp_path: Path, fake_open_client):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("YAPI_MCP_CONFIG", str(tmp_path / ".yapi-mcp.json"))
    _write_config(tmp_path, {"tokens": {}})

    out = json.loads(yapi_sync_project_tokens(dry_run=True))
    assert out["dry_run"] is True
    assert out["enumerated"] == 3  # 7 + 8 dedup, 9
    assert out["would_update"] == 3
    assert out["failed"] == []
    assert not (tmp_path / ".yapi-mcp.json").read_text().count("tok-")
    assert json.loads((tmp_path / ".yapi-mcp.json").read_text())["tokens"] == {}


def test_sync_writes_pool_and_never_echoes_tokens(
    monkeypatch, tmp_path: Path, fake_open_client
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("YAPI_MCP_CONFIG", str(tmp_path / ".yapi-mcp.json"))
    path = _write_config(tmp_path, {"tokens": {"8": "existing"}})

    out = json.loads(yapi_sync_project_tokens())
    assert out["enumerated"] == 3
    assert out["added"] == 2  # 7 and 9 are new; 8 refreshed
    assert out["pool_size"] == 3
    assert out["failed"] == []
    assert str(path) == out["config_file"]
    data = json.loads(path.read_text(encoding="utf-8"))
    # Refresh semantics: fetched tokens overwrite existing pool entries.
    assert data["tokens"] == {"7": "tok-7", "8": "tok-8", "9": "tok-9"}
    assert "tok-7" not in out  # token values never echoed in tool output


def test_sync_refuses_open_token_mode(monkeypatch, tmp_path: Path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("YAPI_MCP_CONFIG", str(tmp_path / ".yapi-mcp.json"))
    client = _FakeClient()
    client.auth_mode = "open"
    monkeypatch.setattr(
        "yapi_mcp.server.open_client", lambda **kwargs: _FakeOpenClient(client)
    )
    out = json.loads(yapi_sync_project_tokens())
    assert "error" in out
    assert out["errcode"] is None


def test_sync_filters_by_project_ids(monkeypatch, tmp_path: Path, fake_open_client):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("YAPI_MCP_CONFIG", str(tmp_path / ".yapi-mcp.json"))
    _write_config(tmp_path, {"tokens": {}})

    out = json.loads(yapi_sync_project_tokens(project_ids=[42]))
    assert out["enumerated"] == 1
    assert out["pool_size"] == 1
