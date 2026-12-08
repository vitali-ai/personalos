#!/usr/bin/env python3
"""The assistant's own Telegram bot for PersonalOS (optional).

People write to the bot directly (they must press Start first — a bot cannot open a chat itself).
The assistant reads and answers as the bot, not from the owner's account.

Commands:
  poll [--minutes M]          wait for new messages to the bot; print them and exit (run in background)
  send CHAT_ID TEXT [--md]    send a message as the bot (--md: *bold*, _italic_)
  chats                       people who have written to the bot (name, chat id)
  download FILE_ID --out DIR  save a file (voice, photo, document) someone sent to the bot
  setup                       set the bot's description (telegram_bot.* in config.json)

Create the bot with BotFather and put {"token": "..."} into telegram_bot.json in the config
folder (~/.config/personalos/ or $PERSONALOS_CONF_DIR), mode 600. Never in the repository.
"""
import argparse
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _config  # noqa: E402  (tools/_config.py: settings from outside the repository)

CONF_DIR = _config.CONF_DIR
CONF = CONF_DIR / "telegram_bot.json"
STATE = CONF_DIR / "telegram_bot_state.json"


def token():
    try:
        return json.loads(CONF.read_text())["token"]
    except Exception:
        sys.exit(f"No bot token in {CONF}")


def api(method, **params):
    data = urllib.parse.urlencode({k: (json.dumps(v) if isinstance(v, (dict, list)) else v)
                                   for k, v in params.items() if v is not None}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token()}/{method}", data=data)
    with urllib.request.urlopen(req, timeout=70) as r:
        res = json.load(r)
    if not res.get("ok"):
        raise RuntimeError(res)
    return res["result"]


def load_state():
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {"offset": 0, "chats": {}}


def save_state(st):
    _config.write_private(STATE, json.dumps(st, ensure_ascii=False))


def describe(msg):
    if msg.get("text"):
        return msg["text"]
    for kind in ("voice", "photo", "document", "video", "sticker", "audio"):
        if kind in msg:
            cap = msg.get("caption", "")
            obj = msg[kind][-1] if kind == "photo" else msg[kind]
            return f"[{kind} file_id={obj.get('file_id')}] {cap}".strip()
    return "[message]"


def cmd_poll(args):
    st = load_state()
    deadline = time.time() + args.minutes * 60
    while time.time() < deadline:
        try:
            ups = api("getUpdates", offset=st["offset"] or None, timeout=50, allowed_updates=["message"])
        except Exception as e:
            print(f"(poll failed: {e})", file=sys.stderr)
            time.sleep(10)
            continue
        got = []
        for u in ups:
            st["offset"] = u["update_id"] + 1
            m = u.get("message")
            if not m:
                continue
            frm = m.get("from", {})
            name = " ".join(x for x in (frm.get("first_name"), frm.get("last_name")) if x) or frm.get("username", "?")
            st["chats"][str(m["chat"]["id"])] = name
            got.append((name, m))
        save_state(st)
        if got:
            for name, m in got:
                ts = time.strftime("%Y-%m-%d %H:%M", time.localtime(m["date"]))
                print(f"# BOT message from {name} (chat {m['chat']['id']}, msg {m['message_id']})")
                print(f"{ts}  {name}: {describe(m)}")
            return
    print("No messages.")


def cmd_send(args):
    r = api("sendMessage", chat_id=args.chat_id, text=args.text, parse_mode="Markdown" if args.md else None)
    print(f"Sent as bot to chat {args.chat_id}, message id {r['message_id']}")


def cmd_download(args):
    f = api("getFile", file_id=args.file_id)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    dest = out / Path(f["file_path"]).name
    urllib.request.urlretrieve(f"https://api.telegram.org/file/bot{token()}/{f['file_path']}", dest)
    print(dest)


def cmd_chats(_):
    for cid, name in load_state()["chats"].items():
        print(f"{cid}\t{name}")


def cmd_setup(_):
    api("setMyDescription", description=_config.get("telegram_bot.description"))
    api("setMyShortDescription", short_description=_config.get("telegram_bot.short_description"))
    print("Description set.")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    pl = sub.add_parser("poll")
    pl.add_argument("--minutes", type=float, default=720)
    s = sub.add_parser("send")
    s.add_argument("chat_id")
    s.add_argument("text")
    s.add_argument("--md", action="store_true")
    sub.add_parser("chats")
    dl = sub.add_parser("download")
    dl.add_argument("file_id")
    dl.add_argument("--out", required=True)
    sub.add_parser("setup")
    args = p.parse_args()
    globals()[f"cmd_{args.cmd}"](args)


if __name__ == "__main__":
    main()
