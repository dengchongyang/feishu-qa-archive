"""输出目录解析。"""

from __future__ import annotations

from pathlib import Path

from config import settings

_REPO_ROOT = Path(__file__).resolve().parent.parent


def workspace_root() -> Path:
    return _REPO_ROOT


def output_root() -> Path:
    raw = (settings.output_root or "output").strip()
    p = Path(raw)
    return p if p.is_absolute() else (_REPO_ROOT / p).resolve()


def conversation_log_dir() -> Path:
    return output_root() / "conversation_log"


def ensure_output_dirs() -> None:
    conversation_log_dir().mkdir(parents=True, exist_ok=True)
