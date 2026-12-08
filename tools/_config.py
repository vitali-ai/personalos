"""Settings for the PersonalOS tools, read from a file OUTSIDE the repository.

Location: $PERSONALOS_CONF_DIR/config.json, by default ~/.config/personalos/config.json.
An example is in config.example/config.json. Missing keys fall back to DEFAULTS, so every
tool works without the file; only the personal values (signature, chat ids) need it.

Keys and sessions (Telegram, Google, IMAP, bot token) are separate files in the same folder,
written by each tool's own sign-in command with owner-only permissions.
"""
import json
import os
import sys
from pathlib import Path

CONF_DIR = Path(os.environ.get("PERSONALOS_CONF_DIR", Path.home() / ".config" / "personalos")).expanduser()
CONFIG_FILE = CONF_DIR / "config.json"

DEFAULTS = {
    "owner_name": "the owner",
    "assistant_signature": "-- assistant",
    "telegram": {
        "inbox_chat_id": None,
        "triggers": [],
        "skip_chats": [],
    },
    "telegram_bot": {
        "description": "An AI assistant. You can write here directly: I answer myself and pass important things on.",
        "short_description": "AI assistant",
    },
}


def _merge(base, extra):
    out = dict(base)
    for k, v in (extra or {}).items():
        out[k] = _merge(base[k], v) if isinstance(v, dict) and isinstance(base.get(k), dict) else v
    return out


def load():
    if not CONFIG_FILE.exists():
        return DEFAULTS
    try:
        return _merge(DEFAULTS, json.loads(CONFIG_FILE.read_text(encoding="utf-8")))
    except json.JSONDecodeError as e:
        sys.exit(f"{CONFIG_FILE} is not valid JSON: {e}")


def get(dotted, default=None):
    """get("telegram.inbox_chat_id") -> value or default."""
    node = load()
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return default
        node = node[part]
    return default if node is None else node


def ensure_dir():
    """Create the config folder readable by the owner only (mode 700) and return it."""
    CONF_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(CONF_DIR, 0o700)
    return CONF_DIR


def write_private(path, text):
    """Write a file that is owner-only (mode 600) from the first byte, never world-readable."""
    path = Path(path)
    if path.parent == CONF_DIR:
        ensure_dir()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    os.chmod(path, 0o600)


def refuse_private(path):
    """Stop if a file to be sent or attached lives in the config folder (keys, sessions, tokens)."""
    real = Path(path).expanduser().resolve()
    conf = CONF_DIR.resolve()
    if real == conf or conf in real.parents:
        sys.exit(f"Refusing to send {real}: files from the config folder hold keys and sessions.")
    return real
