#!/usr/bin/env python3
"""Telegram -> PersonalOS: access to the owner's own Telegram account: reading, and sending on request.

Commands:
  login                       one-time sign-in, run by the owner in a terminal (asks for keys, phone, code)
  status                      say whether the connection is set up
  dialogs [--limit N]         list recent chats: id, type, unread, name
  read CHAT [--limit N] [--days D]   print messages of one chat (CHAT is an id, @username or part of the name)
  search TEXT [--chat CHAT] [--limit N]   find messages by text
  send CHAT TEXT [--file F] [--md] [--yes]   send one message (with --file the text is the caption)
                              from the owner's account; without --yes it only shows who would get it
                              (dry run). CHAT "me" is Saved Messages.
  wait CHAT [CHAT ...] [--minutes M]   block until someone else writes in one of the chats, then print
                              the new messages and exit; exits quietly after M minutes (default 55)
  media CHAT --out DIR [--limit N]   save photos, documents and voice messages from the last N
                              messages of a chat into DIR (a folder outside the repository)
  recent [--hours H] [--since-last] [--skip CHAT ...] [--all]   incoming messages of the last hours
                              in personal chats and groups (channels and bots only with --all);
                              chats from telegram.skip_chats in the config are never opened
  listen [--inbox ID] [--trigger W ...] [--watch ID ...]   background listener, see routines/telegram-listen.md
  transcribe CHAT [MSG_ID]    Telegram's own speech-to-text of a voice message (needs Premium)
  react CHAT MSG_ID EMOJI     put a reaction on a message
  mkgroup TITLE               create a private group with only the owner (the assistant's inbox)
  delete CHAT --match TEXT [--limit N] [--yes]   delete messages containing TEXT;
                              cannot be undone; without --yes only lists them
  logout                      end the session and delete local keys

Messages go out under the owner's own name, so `send` is used only for a message the owner
asked for or a standing permission covers. The script never marks anything as read.
Keys and the session live in the config folder (~/.config/personalos/ or $PERSONALOS_CONF_DIR),
readable by the owner only; nothing secret goes into the repository. API keys come from
https://my.telegram.org -> API development tools. Personal settings (signature, inbox group,
trigger words, chats to skip) are read from config.json there, see config.example/.

Needs the Telethon library. If it is missing, the script re-runs itself with the
interpreter from <config folder>/tg-venv (python3 -m venv ... && pip install telethon).
"""
import argparse
import asyncio
import sqlite3
import getpass
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _config  # noqa: E402  (tools/_config.py: settings from outside the repository)

HOME_CONF = _config.CONF_DIR
CONF = HOME_CONF / "telegram.json"
SESSION = HOME_CONF / "telegram"  # Telethon adds .session
VENV_PY = HOME_CONF / "tg-venv" / "bin" / "python"

try:
    from telethon import TelegramClient
    from telethon.errors import PasswordHashInvalidError, SessionPasswordNeededError
    from telethon.tl.types import Channel, Chat, User
except ModuleNotFoundError:
    if VENV_PY.exists() and not os.environ.get("TG_REEXEC"):
        os.environ["TG_REEXEC"] = "1"
        os.execv(str(VENV_PY), [str(VENV_PY), *sys.argv])
    sys.exit(f"Telethon is not installed. Run: python3 -m venv {VENV_PY.parent.parent} && "
             f"{VENV_PY.parent}/pip install telethon")


def load_conf():
    if not CONF.exists():
        return None
    return json.loads(CONF.read_text())


def save_conf(conf):
    _config.write_private(CONF, json.dumps(conf))


def protect_session():
    f = Path(str(SESSION) + ".session")
    if f.exists():
        os.chmod(f, 0o600)


def client_from_conf():
    conf = load_conf()
    if not conf:
        sys.exit("Not set up. The owner runs once: python3 tools/telegram/telegram.py login")
    return TelegramClient(str(SESSION), int(conf["api_id"]), conf["api_hash"])


async def connected():
    # The session file is SQLite; a background `wait` may hold it for a moment.
    # Retry only the connect step (nothing has been sent yet), so no duplicates.
    for attempt in range(20):
        try:
            client = client_from_conf()
            await client.connect()
            break
        except sqlite3.OperationalError as e:
            if "locked" not in str(e) or attempt == 19:
                raise
            await asyncio.sleep(1.5)
    protect_session()
    if not await client.is_user_authorized():
        await client.disconnect()
        sys.exit("Session is not signed in. The owner runs: python3 tools/telegram/telegram.py login")
    return client


def kind(entity):
    if isinstance(entity, User):
        return "bot" if entity.bot else "user"
    if isinstance(entity, Chat):
        return "group"
    if isinstance(entity, Channel):
        return "channel" if entity.broadcast else "group"
    return "?"


def name_of(entity):
    if isinstance(entity, User):
        full = " ".join(p for p in (entity.first_name, entity.last_name) if p)
        return full or (entity.username or str(entity.id))
    return getattr(entity, "title", None) or str(getattr(entity, "id", "?"))


async def resolve(client, ref):
    try:
        return await client.get_entity(int(ref))
    except (ValueError, TypeError):
        pass
    if ref.startswith("@"):
        return await client.get_entity(ref)
    needle = ref.lower()
    matches = []
    async for d in client.iter_dialogs():
        if needle in (d.name or "").lower():
            matches.append(d)
    if not matches:
        sys.exit(f"No chat matches: {ref}")
    if len(matches) > 1:
        exact = [d for d in matches if (d.name or "").lower() == needle]
        if len(exact) == 1:
            return exact[0].entity
        lines = "\n".join(f"  {d.id}\t{d.name}" for d in matches[:20])
        sys.exit(f"Several chats match, use the id:\n{lines}")
    return matches[0].entity


def fmt(msg, sender_name):
    when = msg.date.astimezone().strftime("%Y-%m-%d %H:%M")
    text = msg.message or ""
    if msg.media and not text:
        text = f"[{type(msg.media).__name__.replace('MessageMedia', '').lower() or 'media'}]"
    elif msg.media:
        text += " [+media]"
    return f"{when}  {sender_name}: {text}"


async def sender_label(msg, cache):
    if msg.out:
        return "me"
    sid = msg.sender_id
    if sid not in cache:
        sender = await msg.get_sender()
        cache[sid] = name_of(sender) if sender else "?"
    return cache[sid]


async def cmd_login(_):
    conf = load_conf() or {}
    if not conf.get("api_id"):
        print("Keys: https://my.telegram.org -> API development tools.")
        conf["api_id"] = input("api_id: ").strip()
        conf["api_hash"] = getpass.getpass("api_hash (hidden): ").strip()
        save_conf(conf)
    _config.ensure_dir()
    client = TelegramClient(str(SESSION), int(conf["api_id"]), conf["api_hash"])
    await client.connect()
    protect_session()
    if not await client.is_user_authorized():
        phone = input("Phone, with country code: ").strip()
        await client.send_code_request(phone)
        code = input("Code from Telegram: ").strip()
        try:
            await client.sign_in(phone, code)
        except SessionPasswordNeededError:
            print("This account has a cloud password (Telegram: Settings -> Privacy and Security -> "
                  "Two-Step Verification). It is the password you set yourself, not the code.")
            for attempt in range(3):
                try:
                    await client.sign_in(password=getpass.getpass("Two-step password (hidden): "))
                    break
                except PasswordHashInvalidError:
                    print("Wrong password." + (" Try again." if attempt < 2 else ""))
            else:
                await client.disconnect()
                sys.exit("Not signed in. Reset the password in the Telegram app "
                         "(Two-Step Verification -> Forgot password), then run login again.")
    me = await client.get_me()
    protect_session()
    print(f"Signed in as {name_of(me)}.")
    await client.disconnect()


async def cmd_status(_):
    if not load_conf():
        print("not set up")
        return
    client = client_from_conf()
    await client.connect()
    ok = await client.is_user_authorized()
    print("connected" if ok else "keys saved, not signed in")
    await client.disconnect()


async def cmd_dialogs(args):
    client = await connected()
    async for d in client.iter_dialogs(limit=args.limit):
        last = d.date.astimezone().strftime("%Y-%m-%d %H:%M") if d.date else "-"
        print(f"{d.id}\t{kind(d.entity)}\t{d.unread_count}\t{last}\t{d.name}")
    await client.disconnect()


async def cmd_read(args):
    client = await connected()
    entity = await resolve(client, args.chat)
    since = datetime.now(timezone.utc) - timedelta(days=args.days) if args.days else None
    rows, cache = [], {}
    async for msg in client.iter_messages(entity, limit=args.limit):
        if since and msg.date < since:
            break
        if msg.action:
            continue
        rows.append(fmt(msg, await sender_label(msg, cache)))
    print(f"# {name_of(entity)} — {len(rows)} messages")
    print("\n".join(reversed(rows)))
    await client.disconnect()


async def cmd_search(args):
    client = await connected()
    entity = await resolve(client, args.chat) if args.chat else None
    cache = {}
    async for msg in client.iter_messages(entity, search=args.text, limit=args.limit):
        chat = await msg.get_chat()
        print(f"[{name_of(chat)}] " + fmt(msg, await sender_label(msg, cache)))
    await client.disconnect()


async def cmd_send(args):
    client = await connected()
    entity = await client.get_me() if args.chat == "me" else await resolve(client, args.chat)
    target = "Saved Messages" if args.chat == "me" else f"{name_of(entity)} ({kind(entity)}, id {entity.id})"
    if args.file:
        _config.refuse_private(args.file)
    attach = f"\nAttachment: {args.file}" if args.file else ""
    if not args.yes:
        print(f"Dry run. Would send to: {target}\n---\n{args.text}{attach}\n---\nRepeat with --yes to send.")
    elif args.file:
        msg = await client.send_file(entity, args.file, caption=args.text, parse_mode="md" if args.md else None)
        print(f"Sent to {target} with attachment, message id {msg.id}")
    else:
        msg = await client.send_message(entity, args.text, parse_mode="md" if args.md else None)
        print(f"Sent to {target}, message id {msg.id}")
    await client.disconnect()


async def cmd_wait(args):
    # Connects only for each short check, so other commands can use the session in between.
    client = await connected()
    watched = []
    for ref in args.chats:
        entity = await resolve(client, ref)
        last = 0
        async for msg in client.iter_messages(entity, limit=1):
            last = msg.id
        watched.append([entity, last])
    await client.disconnect()
    deadline = datetime.now(timezone.utc) + timedelta(minutes=args.minutes)
    found = False
    while not found and datetime.now(timezone.utc) < deadline:
        await asyncio.sleep(args.every)
        try:
            client = await connected()
        except Exception:
            continue
        try:
            for item in watched:
                entity, last = item
                fresh, cache = [], {}
                async for msg in client.iter_messages(entity, min_id=last, limit=20):
                    if not msg.action:
                        fresh.append(msg)
                if fresh:
                    item[1] = max(m.id for m in fresh)
                if any(not m.out for m in fresh):
                    found = True
                    print(f"# NEW in {name_of(entity)}")
                    for m in reversed(fresh):
                        print(fmt(m, await sender_label(m, cache)))
        except Exception as e:
            print(f"(check failed: {type(e).__name__})", file=sys.stderr)
        finally:
            await client.disconnect()
    if not found:
        print("No new messages.")


async def cmd_media(args):
    client = await connected()
    entity = await resolve(client, args.chat)
    out = Path(args.out).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    async for msg in client.iter_messages(entity, limit=args.limit):
        if msg.photo:
            path = await client.download_media(msg, file=str(out / f"{entity.id}_{msg.id}.jpg"))
            print(f"{msg.date.astimezone():%Y-%m-%d %H:%M}\t{'me' if msg.out else name_of(entity)}\t{path}")
        elif msg.document or msg.voice:
            # Our own file name, never the sender's: a crafted name must not choose the path.
            ext = (msg.file.ext or "") if msg.file else ""
            path = await client.download_media(msg, file=str(out / f"{entity.id}_{msg.id}{ext}"))
            print(f"{msg.date.astimezone():%Y-%m-%d %H:%M}\t{'me' if msg.out else name_of(entity)}\t{path}")
    await client.disconnect()


async def cmd_recent(args):
    # Incoming messages of the last N hours across personal chats and groups.
    # Channels and bots are skipped unless --all; --skip takes chat names to leave unopened.
    client = await connected()
    now = datetime.now(timezone.utc)
    since = now - timedelta(hours=args.hours)
    mark = HOME_CONF / "telegram_recent_at"
    if args.since_last and mark.exists():
        # Continue from the previous sweep, but never look back further than --hours.
        since = max(since, datetime.fromisoformat(mark.read_text().strip()))
    skip = {s.lower() for s in (args.skip or []) + list(_config.get("telegram.skip_chats", []))}
    print(f"# since {since.astimezone():%Y-%m-%d %H:%M}")
    async for d in client.iter_dialogs(limit=args.dialogs):
        if not d.date or d.date < since:
            continue  # pinned chats come first regardless of date
        e = d.entity
        if d.name.lower() in skip:
            print(f"# {d.name} — skipped")
            continue
        broadcast = getattr(e, "broadcast", False)
        if not args.all and (broadcast or getattr(e, "bot", False)):
            continue
        rows, cache, incoming = [], {}, 0
        async for msg in client.iter_messages(e, limit=args.per_chat):
            if msg.date < since:
                break
            if msg.action:
                continue
            incoming += 0 if msg.out else 1
            rows.append(fmt(msg, await sender_label(msg, cache)))
        if incoming:
            print(f"# {d.name} ({kind(e)}, unread {d.unread_count})")
            print("\n".join(reversed(rows)))
    if args.since_last:
        _config.write_private(mark, now.isoformat())
    await client.disconnect()


async def cmd_delete(args):
    # Deletion cannot be undone. Without --yes only lists what would be deleted.
    client = await connected()
    entity = await resolve(client, args.chat)
    needle = args.match.lower()
    hits, cache = [], {}
    async for msg in client.iter_messages(entity, limit=args.limit):
        if not msg.action and needle in (msg.message or "").lower():
            hits.append(msg)
    hits.reverse()
    for m in hits:
        print(fmt(m, await sender_label(m, cache)))
    if not args.yes:
        print(f"Dry run. Would delete {len(hits)} messages in {name_of(entity)}. Repeat with --yes to delete.")
    elif hits:
        await client.delete_messages(entity, [m.id for m in hits])
        print(f"Deleted {len(hits)} messages in {name_of(entity)}.")
    await client.disconnect()


async def cmd_mkgroup(args):
    # Creates a private supergroup with only the owner in it (used as the assistant's inbox).
    from telethon.tl.functions.channels import CreateChannelRequest
    client = await connected()
    r = await client(CreateChannelRequest(title=args.title, about=args.about or "", megagroup=True))
    ch = r.chats[0]
    print(f"Created group {ch.title}, id -100{ch.id}")
    await client.disconnect()


LISTEN_STATE = HOME_CONF / "telegram_listen_state.json"
ACK_EMOJI = "✍"


async def react(client, entity, msg_id, emoji):
    from telethon.tl.functions.messages import SendReactionRequest
    from telethon.tl.types import ReactionEmoji
    reaction = [ReactionEmoji(emoticon=emoji)] if emoji and emoji != "none" else []
    await client(SendReactionRequest(peer=entity, msg_id=msg_id, reaction=reaction))


async def cmd_react(args):
    client = await connected()
    entity = await resolve(client, args.chat)
    await react(client, entity, args.msg_id, args.emoji)
    print(f"Reacted {args.emoji} to message {args.msg_id} in {name_of(entity)}")
    await client.disconnect()


SIGNATURE = _config.get("assistant_signature", "-- assistant")


async def cmd_listen(args):
    """Polls briefly every --every seconds and exits on the first trigger:
    - any owner message (not signed by the assistant) in the --inbox chat;
    - an owner message in any chat starting with one of --trigger words;
    - any message from someone else in a --watch chat.
    Prints the trigger and a short context, then exits so the assistant can act and restart it."""
    triggers = [t.lower() for t in (args.trigger or _config.get("telegram.triggers", []))]
    inbox_id = args.inbox or _config.get("telegram.inbox_chat_id")
    inbox = str(inbox_id) if inbox_id else None
    watch = {str(w) for w in (args.watch or [])}
    try:
        state = json.loads(LISTEN_STATE.read_text())
    except Exception:
        state = {}
    first = not state
    deadline = datetime.now(timezone.utc) + timedelta(minutes=args.minutes)
    while datetime.now(timezone.utc) < deadline:
        try:
            client = await connected()
        except Exception:
            await asyncio.sleep(args.every)
            continue
        hits = []
        try:
            async for d in client.iter_dialogs(limit=args.dialogs):
                top = d.message.id if d.message else 0
                key = str(d.id)
                last = state.get(key)
                state[key] = max(top, last or 0)
                if first or last is None or top <= last:
                    continue
                is_inbox = inbox is not None and key == inbox
                is_watch = key in watch
                fresh = [m async for m in client.iter_messages(d.entity, min_id=last, limit=30)]
                signed_ids = set()
                if is_watch:
                    async for sm in client.iter_messages(d.entity, limit=40):
                        if sm.out and SIGNATURE in (sm.message or ""):
                            signed_ids.add(sm.id)
                for m in reversed(fresh):
                    if m.action:
                        continue
                    text = (m.message or "").strip()
                    signed = SIGNATURE in text
                    if m.out and not signed and is_inbox:
                        hits.append((d, m, "inbox"))
                    elif m.out and not signed and any(text.lower().startswith(t) for t in triggers):
                        hits.append((d, m, "mention"))
                    elif not m.out and is_watch:
                        hits.append((d, m, "reply"))
                    elif m.out and not signed and is_watch and not d.is_user and m.reply_to_msg_id and m.reply_to_msg_id in signed_ids:
                        # The owner answers right after the assistant's message: treat it as addressed to the assistant.
                        hits.append((d, m, "followup"))
            _config.write_private(LISTEN_STATE, json.dumps(state))
            if hits:
                cache = {}
                for d, m, why in hits:
                    if why in ("inbox", "mention", "followup") and not args.no_ack:
                        try:
                            await react(client, d.entity, m.id, ACK_EMOJI)
                        except Exception as e:
                            print(f"(reaction failed: {type(e).__name__})", file=sys.stderr)
                for d, m, why in sorted(hits, key=lambda h: h[1].date):
                    print(f"# {why.upper()} in {d.name} (id {d.id}, msg {m.id})")
                    print(fmt(m, await sender_label(m, cache)))
                    if why == "mention":
                        ctx = [x async for x in client.iter_messages(d.entity, max_id=m.id, limit=args.context)]
                        print("## context")
                        for x in reversed(ctx):
                            if not x.action:
                                print(fmt(x, await sender_label(x, cache)))
                await client.disconnect()
                return
        except Exception as e:
            print(f"(check failed: {type(e).__name__}: {e})", file=sys.stderr)
        finally:
            if client.is_connected():
                await client.disconnect()
        first = False
        await asyncio.sleep(args.every)
    print("No triggers.")


async def cmd_transcribe(args):
    # Telegram's own speech-to-text for a voice message (needs Premium on the owner's account).
    from telethon.tl.functions.messages import TranscribeAudioRequest
    client = await connected()
    entity = await resolve(client, args.chat)
    msg_id = args.msg_id
    if not msg_id:
        async for m in client.iter_messages(entity, limit=20):
            if m.voice:
                msg_id = m.id
                break
    for _ in range(15):
        r = await client(TranscribeAudioRequest(peer=entity, msg_id=msg_id))
        if not getattr(r, "pending", False):
            break
        await asyncio.sleep(2)
    print(r.text)
    await client.disconnect()


async def cmd_logout(_):
    if load_conf():
        client = client_from_conf()
        await client.connect()
        if await client.is_user_authorized():
            await client.log_out()
        else:
            await client.disconnect()
    for f in (CONF, Path(str(SESSION) + ".session")):
        if f.exists():
            f.unlink()
    print("Signed out, local keys deleted.")


def main():
    p = argparse.ArgumentParser(description="Telegram access for PersonalOS")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("login")
    sub.add_parser("status")
    sub.add_parser("logout")
    d = sub.add_parser("dialogs")
    d.add_argument("--limit", type=int, default=40)
    r = sub.add_parser("read")
    r.add_argument("chat")
    r.add_argument("--limit", type=int, default=100)
    r.add_argument("--days", type=int)
    s = sub.add_parser("search")
    s.add_argument("text")
    s.add_argument("--chat")
    s.add_argument("--limit", type=int, default=30)
    w = sub.add_parser("send")
    w.add_argument("chat")
    w.add_argument("text")
    w.add_argument("--file", help="attach a file; the text becomes its caption")
    w.add_argument("--md", action="store_true", help="Telegram markdown: **bold**, __italic__, `code`")
    w.add_argument("--yes", action="store_true")
    wt = sub.add_parser("wait")
    wt.add_argument("chats", nargs="+")
    wt.add_argument("--minutes", type=float, default=55)
    wt.add_argument("--every", type=float, default=15)
    md = sub.add_parser("media")
    md.add_argument("chat")
    md.add_argument("--out", required=True)
    md.add_argument("--limit", type=int, default=5)
    rc = sub.add_parser("recent")
    rc.add_argument("--hours", type=float, default=24)
    rc.add_argument("--dialogs", type=int, default=150)
    rc.add_argument("--per-chat", type=int, default=30)
    rc.add_argument("--skip", nargs="*")
    rc.add_argument("--all", action="store_true")
    rc.add_argument("--since-last", action="store_true")
    mg = sub.add_parser("mkgroup")
    mg.add_argument("title")
    mg.add_argument("--about")
    ls = sub.add_parser("listen")
    ls.add_argument("--inbox", type=int, help="chat id of the assistant's inbox group (default: telegram.inbox_chat_id)")
    ls.add_argument("--trigger", nargs="*", default=[], help="words that start an owner message addressed to the assistant (default: telegram.triggers)")
    ls.add_argument("--watch", nargs="*", type=int, default=[], help="chat ids where any reply from others wakes the assistant")
    ls.add_argument("--minutes", type=float, default=720)
    ls.add_argument("--every", type=float, default=20, help="seconds between checks")
    ls.add_argument("--dialogs", type=int, default=60)
    ls.add_argument("--context", type=int, default=15)
    ls.add_argument("--no-ack", action="store_true", help="don't put the ✍ reaction on a task message")
    tr = sub.add_parser("transcribe")
    tr.add_argument("chat")
    tr.add_argument("msg_id", type=int, nargs="?")
    rx = sub.add_parser("react")
    rx.add_argument("chat")
    rx.add_argument("msg_id", type=int)
    rx.add_argument("emoji")
    dl = sub.add_parser("delete")
    dl.add_argument("chat")
    dl.add_argument("--match", required=True)
    dl.add_argument("--limit", type=int, default=None, help="search only the last N messages")
    dl.add_argument("--yes", action="store_true")
    args = p.parse_args()
    asyncio.run(globals()[f"cmd_{args.cmd}"](args))


if __name__ == "__main__":
    main()
