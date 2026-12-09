"""Persist YApi login session cookies under the user home directory."""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


DEFAULT_SESSION_DIR = Path.home() / ".yapi-mcp"
DEFAULT_SESSION_FILE = DEFAULT_SESSION_DIR / "session.json"


@dataclass
class SessionData:
    base_url: str
    yapi_token: str
    yapi_uid: int
    updated_at: float

    def as_cookie_header(self) -> str:
        return f"_yapi_token={self.yapi_token}; _yapi_uid={self.yapi_uid}"

    def public_dict(self) -> dict[str, Any]:
        return {
            "base_url": self.base_url,
            "uid": self.yapi_uid,
            "updated_at": self.updated_at,
            "has_session": True,
        }


def session_path() -> Path:
    override = os.environ.get("YAPI_SESSION_FILE")
    if override:
        return Path(override).expanduser()
    return DEFAULT_SESSION_FILE


def load_session(base_url: str | None = None) -> SessionData | None:
    path = session_path()
    if not path.is_file():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(raw, dict):
        return None
    token = raw.get("yapi_token") or raw.get("_yapi_token")
    uid = raw.get("yapi_uid") if raw.get("yapi_uid") is not None else raw.get("_yapi_uid")
    stored_base = (raw.get("base_url") or "").rstrip("/")
    if not token or uid is None:
        return None
    if base_url and stored_base and stored_base != base_url.rstrip("/"):
        return None
    try:
        return SessionData(
            base_url=stored_base or (base_url or ""),
            yapi_token=str(token),
            yapi_uid=int(uid),
            updated_at=float(raw.get("updated_at") or 0),
        )
    except (TypeError, ValueError):
        return None


def save_session(*, base_url: str, yapi_token: str, yapi_uid: int) -> SessionData:
    path = session_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    data = SessionData(
        base_url=base_url.rstrip("/"),
        yapi_token=yapi_token,
        yapi_uid=int(yapi_uid),
        updated_at=time.time(),
    )
    path.write_text(
        json.dumps(asdict(data), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return data


def clear_session() -> None:
    path = session_path()
    if path.is_file():
        path.unlink()
