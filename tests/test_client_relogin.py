from unittest.mock import MagicMock, patch

import httpx

from yapi_mcp.client import YapiClient, YapiError
from yapi_mcp.config import YapiSettings
from yapi_mcp.session import clear_session, save_session


class _Resp:
    def __init__(self, body, cookies=None, status_code=200):
        self._body = body
        self.status_code = status_code
        self.cookies = cookies or httpx.Cookies()

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("err", request=MagicMock(), response=MagicMock())

    def json(self):
        return self._body


def test_open_token_mode_no_login(monkeypatch, tmp_path):
    monkeypatch.setenv("YAPI_SESSION_FILE", str(tmp_path / "s.json"))
    clear_session()
    settings = YapiSettings(
        base_url="https://yapi.example.com",
        token="plain-project-open-token",
        email="a@b.c",
        password="x",
    )
    with patch("httpx.Client") as client_cls:
        http = MagicMock()
        client_cls.return_value = http
        http.request.return_value = _Resp({"errcode": 0, "data": {"name": "demo"}})
        client = YapiClient(settings)
        assert client.auth_mode == "open"
        data = client.get_project(1)
        assert data["name"] == "demo"
        # open token should be passed as query token=
        args, kwargs = http.request.call_args
        assert kwargs["params"]["token"] == "plain-project-open-token"


def test_session_40011_triggers_relogin(monkeypatch, tmp_path):
    monkeypatch.setenv("YAPI_SESSION_FILE", str(tmp_path / "s.json"))
    clear_session()
    save_session(base_url="https://yapi.example.com", yapi_token="old", yapi_uid=1)
    settings = YapiSettings(
        base_url="https://yapi.example.com",
        email="user@example.com",
        password="secret",
    )

    calls = {"n": 0}

    def request(method, path, params=None, json=None):
        calls["n"] += 1
        if path == "/api/project/get" and calls["n"] == 1:
            return _Resp({"errcode": 40011, "errmsg": "请登录..."})
        if path == "/api/project/get":
            return _Resp({"errcode": 0, "data": {"name": "ok"}})
        raise AssertionError(path)

    login_cookies = httpx.Cookies()
    login_cookies.set("_yapi_token", "newtok")
    login_cookies.set("_yapi_uid", "9")

    with patch("httpx.Client") as client_cls:
        http = MagicMock()
        http.__enter__.return_value = http
        http.__exit__.return_value = False
        client_cls.return_value = http
        http.request.side_effect = request
        http.post.return_value = _Resp(
            {"errcode": 0, "data": {"_id": 9}},
            cookies=login_cookies,
        )
        # First Client() is YapiClient._http; login_with_password creates another.
        client = YapiClient(settings)
        assert client.auth_mode == "session"
        data = client.get_project(1305)
        assert data["name"] == "ok"
        assert http.post.called
