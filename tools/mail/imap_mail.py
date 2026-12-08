#!/usr/bin/env python3
"""Any IMAP mailbox — daily spam triage and reading for PersonalOS.

Nothing is deleted for good: spam is MOVED to the server's spam folder, ordinary mail
is only marked as read. The certificate is checked as usual; if it is expired or invalid
the connection fails on purpose (ask the server's administrator to renew it; never switch
checks off).

Several mailboxes: give each a name with --account (default "default"). Settings of an
account live in imap_<account>.json in the config folder (~/.config/personalos/ or
$PERSONALOS_CONF_DIR), owner-only.

Commands:
  setup               run by the owner in their own terminal: asks host, address and password
  folders             list folders and which one is used for spam
  list [--all] [--max N]   unread (or all) messages in INBOX: id, date, from, subject
  show ID             headers and the first lines of the text
  spam ID [ID ...]    move messages to the spam folder
  markread ID [ID ...]  mark messages as read

The password lives only in the account file and is never printed.
"""
import argparse
import email
import email.header
import email.utils
import getpass
import imaplib
import json
import os
import re
import ssl
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _config  # noqa: E402  (tools/_config.py: settings from outside the repository)

CONFIG = None  # set from --account in main()


def account_file(name):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        sys.exit("Account name: letters, digits, '-' and '_' only.")
    return _config.CONF_DIR / f"imap_{name}.json"


def load():
    if not CONFIG.exists():
        sys.exit(f"No settings in {CONFIG}. Run in your own terminal: python3 {Path(__file__).name} --account NAME setup")
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def connect():
    cfg = load()
    ctx = ssl.create_default_context()  # normal certificate checks; never weakened here
    try:
        conn = imaplib.IMAP4_SSL(cfg["host"], int(cfg.get("port", 993)), ssl_context=ctx)
    except ssl.SSLCertVerificationError as e:
        sys.exit(f"Certificate check failed ({e.verify_message}). The server owner has to renew the certificate.")
    conn.login(cfg["user"], cfg["password"])
    return conn


def decode(value):
    if not value:
        return ""
    parts = []
    for text, charset in email.header.decode_header(value):
        if isinstance(text, bytes):
            try:
                text = text.decode(charset or "utf-8", errors="replace")
            except LookupError:
                text = text.decode("utf-8", errors="replace")
        parts.append(text)
    return " ".join("".join(parts).split())


def spam_folder(conn):
    typ, data = conn.list()
    names = []
    for raw in data or []:
        line = raw.decode("utf-8", errors="replace")
        m = re.match(r'\((?P<flags>[^)]*)\) "?(?P<sep>[^" ]*)"? "?(?P<name>.+?)"?$', line)
        if not m:
            continue
        names.append((m.group("flags"), m.group("name")))
    for flags, name in names:
        if "\\Junk" in flags:
            return name, names
    for flags, name in names:
        if name.lower().split(".")[-1].split("/")[-1] in ("junk", "spam", "junk e-mail", "junk email"):
            return name, names
    return None, names


def cmd_setup(args):
    print("IMAP mailbox setup. The password is stored only in", CONFIG)
    host = input("IMAP host (e.g. imap.example.com): ").strip()
    if not host:
        sys.exit("The host is required.")
    port = input("Port [993]: ").strip() or "993"
    user = input("Login (usually the mailbox address): ").strip()
    password = getpass.getpass("Password (not shown): ")
    _config.write_private(CONFIG, json.dumps({"host": host, "port": int(port), "user": user, "password": password}))
    print(f"Saved. Check with: {Path(__file__).name} --account {CONFIG.stem[5:]} folders")


def cmd_folders(args):
    conn = connect()
    junk, names = spam_folder(conn)
    for flags, name in names:
        print(("* " if name == junk else "  ") + name + (f"   ({flags})" if flags else ""))
    print("Spam folder:", junk or "not found")
    conn.logout()


def cmd_list(args):
    conn = connect()
    conn.select("INBOX", readonly=True)
    typ, data = conn.uid("search", None, "ALL" if args.all else "UNSEEN")
    uids = data[0].split() if data and data[0] else []
    uids = uids[-args.max:]
    print(f"# {len(uids)} messages ({'all' if args.all else 'unread'})")
    for uid in reversed(uids):
        typ, msg_data = conn.uid("fetch", uid, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])")
        if not msg_data or not msg_data[0]:
            continue
        msg = email.message_from_bytes(msg_data[0][1])
        date = msg.get("Date", "")
        try:
            date = email.utils.parsedate_to_datetime(date).astimezone().strftime("%Y-%m-%d %H:%M")
        except Exception:
            pass
        print(f"{uid.decode():>7}  {date}  {decode(msg.get('From'))[:48]:48}  {decode(msg.get('Subject'))[:90]}")
    conn.logout()


def cmd_show(args):
    conn = connect()
    conn.select("INBOX", readonly=True)
    typ, msg_data = conn.uid("fetch", args.id, "(BODY.PEEK[])")
    if not msg_data or not msg_data[0]:
        sys.exit("No such message.")
    msg = email.message_from_bytes(msg_data[0][1])
    for h in ("From", "To", "Date", "Subject", "Reply-To", "List-Unsubscribe"):
        if msg.get(h):
            print(f"{h}: {decode(msg.get(h))[:200]}")
    text = ""
    for part in msg.walk():
        if part.get_content_type() == "text/plain" and not part.get_filename():
            payload = part.get_payload(decode=True) or b""
            text = payload.decode(part.get_content_charset() or "utf-8", errors="replace")
            break
    if not text:
        for part in msg.walk():
            if part.get_content_type() == "text/html":
                payload = part.get_payload(decode=True) or b""
                text = re.sub(r"<[^>]+>", " ", payload.decode(part.get_content_charset() or "utf-8", errors="replace"))
                break
    print()
    print(" ".join(text.split())[: args.chars])
    files = [decode(p.get_filename()) for p in msg.walk() if p.get_filename()]
    if files:
        print("\nAttachments:", ", ".join(files))
    conn.logout()


def cmd_spam(args):
    conn = connect()
    junk, _ = spam_folder(conn)
    if not junk:
        sys.exit("Spam folder not found; nothing moved.")
    conn.select("INBOX")
    caps = {c.upper() for c in conn.capabilities}
    moved = 0
    for uid in args.ids:
        if "MOVE" in caps:
            typ, _ = conn.uid("move", uid, '"' + junk + '"')
            if typ != "OK":
                print(f"{uid}: move failed, left in place")
                continue
        elif "UIDPLUS" in caps:
            # Copy, then expunge only this one message by UID — never other messages
            # that another mail client may have flagged as deleted.
            typ, _ = conn.uid("copy", uid, '"' + junk + '"')
            if typ != "OK":
                print(f"{uid}: copy failed, left in place")
                continue
            conn.uid("store", uid, "+FLAGS", "(\\Seen \\Deleted)")
            conn.uid("expunge", uid)
        else:
            sys.exit("The server supports neither MOVE nor UIDPLUS; nothing moved (a plain EXPUNGE "
                     "could erase other deleted-flagged mail).")
        moved += 1
    print(f"Moved {moved} messages to {junk}.")
    conn.logout()


def cmd_markread(args):
    conn = connect()
    conn.select("INBOX")
    for uid in args.ids:
        conn.uid("store", uid, "+FLAGS", "(\\Seen)")
    print(f"Marked {len(args.ids)} messages as read.")
    conn.logout()


def uid_arg(value):
    # Plain message UIDs only: a set like "1:*" would act on the whole mailbox.
    if not value.isdigit():
        raise argparse.ArgumentTypeError(f"not a message id: {value!r} (digits only)")
    return value


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--account", default="default", help="mailbox name (settings in imap_<account>.json)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("setup").set_defaults(func=cmd_setup)
    sub.add_parser("folders").set_defaults(func=cmd_folders)
    ls = sub.add_parser("list")
    ls.add_argument("--all", action="store_true")
    ls.add_argument("--max", type=int, default=60)
    ls.set_defaults(func=cmd_list)
    sh = sub.add_parser("show")
    sh.add_argument("id", type=uid_arg)
    sh.add_argument("--chars", type=int, default=700)
    sh.set_defaults(func=cmd_show)
    sp = sub.add_parser("spam")
    sp.add_argument("ids", nargs="+", type=uid_arg)
    sp.set_defaults(func=cmd_spam)
    mr = sub.add_parser("markread")
    mr.add_argument("ids", nargs="+", type=uid_arg)
    mr.set_defaults(func=cmd_markread)
    args = ap.parse_args()
    global CONFIG
    CONFIG = account_file(args.account)
    args.func(args)


if __name__ == "__main__":
    main()
