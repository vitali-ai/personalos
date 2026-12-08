#!/usr/bin/env python3
"""Access to a second Google account (for example work mail and calendar) for PersonalOS.

Uses the user's own OAuth client (Google Cloud project, "Desktop app" type).
Calendar is read-only. Mail uses the gmail.modify scope so that messages can be
archived, marked read or moved to Trash. `draft --send` sends a reply the user has
approved; nothing here erases mail permanently.

  setup PATH   remember the OAuth client file downloaded from Google Cloud Console
               (type "Desktop app", Gmail API and Calendar API enabled)
  auth         sign in (the user does it in the browser) and store the token
  status       show which account is connected
  mail         recent inbox messages: --hours N, --query "gmail search", --max N
  read ID      text of one message
  attachments ID   list a message's attachments; --out DIR saves them
  events       calendar events: --days N (from today), --calendar ID
  unsubscribe ADDR…  one-click unsubscribe from senders (dry run without --yes)
  draft        put a draft into the mailbox: --reply-to ID or --to ADDR --subject S, --text-file FILE, --attach FILE; with --send it is sent
               instead (only a text the user approved)
  markread ID…  mark messages as read (they stay in the inbox)
  trash ID…    move messages to Trash (dry run without --yes)
  archive      move messages matching --query out of the inbox (--read also marks them
               read); without --yes only counts and shows a sample
  logout       delete the token and the client file

Keys live in the config folder (~/.config/personalos/ or $PERSONALOS_CONF_DIR) with
owner-only access, never in the repository.
"""
import argparse
import base64
import hashlib
import http.server
import ipaddress
import re
import socket
import json
import os
import secrets
import sys
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _config  # noqa: E402  (tools/_config.py: settings from outside the repository)

HOME_CONF = _config.CONF_DIR
CLIENT = HOME_CONF / "google_work_client.json"
TOKEN = HOME_CONF / "google_work_token.json"
SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/calendar.readonly",
]
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"


def die(msg):
    print(msg, file=sys.stderr)
    sys.exit(1)


def save_private(path, data):
    _config.write_private(path, json.dumps(data))


def client_conf():
    if not CLIENT.exists():
        die("No OAuth client file. Run: work.py setup PATH_TO_DOWNLOADED_JSON")
    raw = json.loads(CLIENT.read_text())
    conf = raw.get("installed") or raw.get("web")
    if not conf:
        die("This file is not an OAuth client of type 'Desktop app'.")
    return conf


def post_form(url, fields):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(fields).encode())
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        die(f"Google refused ({e.code}): {e.read().decode()[:300]}")


def access_token():
    if not TOKEN.exists():
        die("Not signed in. Run: work.py auth")
    tok = json.loads(TOKEN.read_text())
    if tok.get("expires_at", 0) - 60 > datetime.now(timezone.utc).timestamp():
        return tok["access_token"]
    conf = client_conf()
    fresh = post_form(TOKEN_URL, {
        "client_id": conf["client_id"], "client_secret": conf["client_secret"],
        "refresh_token": tok["refresh_token"], "grant_type": "refresh_token",
    })
    tok["access_token"] = fresh["access_token"]
    tok["expires_at"] = datetime.now(timezone.utc).timestamp() + fresh.get("expires_in", 3600)
    save_private(TOKEN, tok)
    return tok["access_token"]


def api(url, params=None):
    if params:
        url += "?" + urllib.parse.urlencode(params, doseq=True)
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + access_token()})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        die(f"Google API error ({e.code}): {e.read().decode()[:300]}")


def cmd_setup(args):
    src = Path(args.path).expanduser()
    if not src.exists():
        die(f"File not found: {src}")
    _config.write_private(CLIENT, src.read_text(encoding="utf-8"))
    client_conf()
    print("Client file stored. The downloaded copy can be deleted. Next: work.py auth")


def cmd_auth(_):
    conf = client_conf()
    state = secrets.token_urlsafe(16)
    verifier = secrets.token_urlsafe(64)  # PKCE, as Google recommends for desktop apps
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    got = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if q.get("state", [""])[0] == state:
                got.update({k: v[0] for k, v in q.items()})
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write("<h3>Done. You can close this window.</h3>".encode())

        def log_message(self, *a):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    redirect = f"http://127.0.0.1:{server.server_port}"
    url = AUTH_URL + "?" + urllib.parse.urlencode({
        "client_id": conf["client_id"], "redirect_uri": redirect, "response_type": "code",
        "scope": " ".join(SCOPES), "access_type": "offline", "prompt": "consent", "state": state,
        "code_challenge": challenge, "code_challenge_method": "S256",
    })
    print("Opening the browser. Sign in with the second account and press Allow.")
    print("If it did not open, paste this address into the browser:\n" + url)
    webbrowser.open(url)
    server.timeout = 300
    while not got:
        server.handle_request()
        if not got:
            break
    if "code" not in got:
        die("No answer from Google (timeout or access denied).")
    tok = post_form(TOKEN_URL, {
        "client_id": conf["client_id"], "client_secret": conf["client_secret"],
        "code": got["code"], "redirect_uri": redirect, "grant_type": "authorization_code",
        "code_verifier": verifier,
    })
    if "refresh_token" not in tok:
        die("Google returned no refresh token. Remove the app's access in the account settings and repeat.")
    save_private(TOKEN, {
        "access_token": tok["access_token"], "refresh_token": tok["refresh_token"],
        "expires_at": datetime.now(timezone.utc).timestamp() + tok.get("expires_in", 3600),
    })
    cmd_status(None)


def cmd_status(_):
    prof = api("https://gmail.googleapis.com/gmail/v1/users/me/profile")
    cals = api("https://www.googleapis.com/calendar/v3/users/me/calendarList", {"maxResults": 50})
    print(f"Connected: {prof['emailAddress']}. Messages: {prof.get('messagesTotal')}.")
    for c in cals.get("items", []):
        print(f"  calendar: {c.get('summaryOverride') or c.get('summary')}  [{c['id']}]")


def header(msg, name):
    for h in msg.get("payload", {}).get("headers", []):
        if h["name"].lower() == name:
            return h["value"]
    return ""


def cmd_mail(args):
    q = args.query or "in:inbox"
    if args.hours:
        after = int((datetime.now(timezone.utc) - timedelta(hours=args.hours)).timestamp())
        q += f" after:{after}"
    lst = api("https://gmail.googleapis.com/gmail/v1/users/me/messages", {"q": q, "maxResults": args.max})
    items = lst.get("messages", [])
    print(f"# {len(items)} messages for: {q}")
    for it in items:
        m = api(f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{it['id']}",
                {"format": "metadata", "metadataHeaders": ["From", "Subject", "Date"]})
        when = datetime.fromtimestamp(int(m["internalDate"]) / 1000).strftime("%Y-%m-%d %H:%M")
        unread = "*" if "UNREAD" in m.get("labelIds", []) else " "
        print(f"{when} {unread} {header(m, 'from')[:50]} | {header(m, 'subject')[:90]}")
        print(f"    {m.get('snippet', '')[:160]}  [{it['id']}]")


def body_text(part):
    if part.get("mimeType") == "text/plain" and part.get("body", {}).get("data"):
        return base64.urlsafe_b64decode(part["body"]["data"]).decode("utf-8", "replace")
    for p in part.get("parts", []) or []:
        t = body_text(p)
        if t:
            return t
    return ""


def cmd_read(args):
    m = api(f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{args.id}", {"format": "full"})
    print(f"From: {header(m, 'from')}\nTo: {header(m, 'to')}\nDate: {header(m, 'date')}\nSubject: {header(m, 'subject')}\n")
    print(body_text(m.get("payload", {})) or m.get("snippet", ""))


def walk_parts(part):
    yield part
    for p in part.get("parts", []) or []:
        yield from walk_parts(p)


def cmd_attachments(args):
    # Lists a message's attachments; with --out saves them into that folder.
    m = api(f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{args.id}", {"format": "full"})
    out = Path(args.out).expanduser() if args.out else None
    if out:
        out.mkdir(parents=True, exist_ok=True)
    for p in walk_parts(m.get("payload", {})):
        name, att = p.get("filename"), p.get("body", {}).get("attachmentId")
        if not name or not att:
            continue
        print(f"{name}  ({p.get('body', {}).get('size', 0)} bytes)")
        if out:
            data = api(f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{args.id}/attachments/{att}")
            (out / f"{args.id}_{Path(name).name}").write_bytes(base64.urlsafe_b64decode(data["data"]))


def post_json(url, payload):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST", headers={
        "Authorization": "Bearer " + access_token(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        die(f"Google API error ({e.code}): {e.read().decode()[:300]}")


def cmd_archive(args):
    # Archiving only removes the INBOX label: nothing is deleted, mail stays searchable.
    base = "https://gmail.googleapis.com/gmail/v1/users/me/messages"
    ids, tok = [], None
    while len(ids) < args.max:
        params = {"q": args.query, "maxResults": 500}
        if tok:
            params["pageToken"] = tok
        r = api(base, params)
        ids += [m["id"] for m in r.get("messages", [])]
        tok = r.get("nextPageToken")
        if not tok:
            break
    ids = ids[:args.max]
    print(f"# {len(ids)} messages match: {args.query}")
    if not args.yes:
        for i in ids[:args.sample]:
            m = api(f"{base}/{i}", {"format": "metadata", "metadataHeaders": ["From", "Subject"]})
            when = datetime.fromtimestamp(int(m["internalDate"]) / 1000).strftime("%Y-%m-%d")
            print(f"{when}  {header(m, 'from')[:40]} | {header(m, 'subject')[:70]}")
        print("Dry run. Repeat with --yes to archive.")
        return
    remove = ["INBOX"] + (["UNREAD"] if args.read else [])
    for n in range(0, len(ids), 1000):
        post_json(base + "/batchModify", {"ids": ids[n:n + 1000], "removeLabelIds": remove})
    print(f"Archived {len(ids)} messages" + (" and marked them read." if args.read else "."))


def public_host(url):
    # The address comes from a header the sender wrote; never let it point inside the local network.
    host = urllib.parse.urlparse(url).hostname
    if not host:
        return False
    try:
        infos = socket.getaddrinfo(host, 443)
    except OSError:
        return False
    return all(ipaddress.ip_address(i[4][0]).is_global for i in infos)


def cmd_unsubscribe(args):
    # One-click unsubscribe (RFC 8058): POST "List-Unsubscribe=One-Click" to the https address
    # from the sender's own List-Unsubscribe header. Same thing Gmail's "Unsubscribe" button does.
    base = "https://gmail.googleapis.com/gmail/v1/users/me/messages"
    for addr in args.senders:
        lst = api(base, {"q": f"from:{addr}", "maxResults": 5})
        url = None
        for it in lst.get("messages", []):
            m = api(f"{base}/{it['id']}", {"format": "metadata",
                                           "metadataHeaders": ["List-Unsubscribe", "List-Unsubscribe-Post"]})
            links = [u for u in re.findall(r"<([^>]+)>", header(m, "list-unsubscribe"))
                     if u.lower().startswith("https://")]
            if links and "one-click" in header(m, "list-unsubscribe-post").lower():
                url = links[0]
                break
        if not url:
            print(f"{addr}: no one-click unsubscribe")
            continue
        if not public_host(url):
            print(f"{addr}: unsubscribe address is not a public host, skipped")
            continue
        if not args.yes:
            print(f"{addr}: would unsubscribe via {urllib.parse.urlparse(url).netloc}")
            continue
        req = urllib.request.Request(url, data=b"List-Unsubscribe=One-Click", method="POST", headers={
            "Content-Type": "application/x-www-form-urlencoded", "User-Agent": "PersonalOS-unsubscribe/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                print(f"{addr}: unsubscribed ({r.status})")
        except urllib.error.HTTPError as e:
            print(f"{addr}: sender answered {e.code}")
        except Exception as e:
            print(f"{addr}: failed ({type(e).__name__})")


def _attach(msg, paths):
    # Adds files to the message as attachments (used for drafts the user reviews and sends themselves).
    import mimetypes
    for raw_path in paths or []:
        f = _config.refuse_private(raw_path)
        ctype = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        maintype, subtype = ctype.split("/", 1)
        msg.add_attachment(f.read_bytes(), maintype=maintype, subtype=subtype, filename=f.name)


def cmd_draft(args):
    # Creates a DRAFT in the mailbox (a reply in the thread of message ID, or a new message).
    # The user opens the draft, edits it and presses Send themselves. With --send the message
    # goes out at once; that is only for a text the user approved for this recipient.
    from email.message import EmailMessage
    if args.to:
        # New email (not a reply): --to ADDR --subject TEXT.
        msg = EmailMessage()
        msg["To"] = args.to
        msg["Subject"] = args.subject or ""
        msg.set_content(Path(args.text_file).expanduser().read_text(encoding="utf-8"))
        _attach(msg, getattr(args, "attach", None))
        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
        if getattr(args, "send", False):
            post_json("https://gmail.googleapis.com/gmail/v1/users/me/messages/send", {"raw": raw})
            print(f"Sent: to {args.to} | {msg['Subject']}")
        else:
            post_json("https://gmail.googleapis.com/gmail/v1/users/me/drafts", {"message": {"raw": raw}})
            print(f"Draft created: to {args.to} | {msg['Subject']}")
        return
    m = api(f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{args.reply_to}",
            {"format": "metadata", "metadataHeaders": ["From", "Subject", "Message-ID", "References", "Reply-To"]})
    subject = header(m, "subject")
    if not subject.lower().startswith("re:"):
        subject = "Re: " + subject
    msg = EmailMessage()
    msg["To"] = header(m, "reply-to") or header(m, "from")
    msg["Subject"] = subject
    mid = header(m, "message-id")
    if mid:
        msg["In-Reply-To"] = mid
        msg["References"] = (header(m, "references") + " " + mid).strip()
    msg.set_content(Path(args.text_file).expanduser().read_text(encoding="utf-8"))
    _attach(msg, getattr(args, "attach", None))
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    if getattr(args, "send", False):
        # Sending is allowed only for a text the user has approved for this very recipient.
        post_json("https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                  {"raw": raw, "threadId": m["threadId"]})
        print(f"Sent: to {msg['To']} | {subject}")
        return
    post_json("https://gmail.googleapis.com/gmail/v1/users/me/drafts",
              {"message": {"raw": raw, "threadId": m["threadId"]}})
    print(f"Draft created: to {msg['To']} | {subject}")


def cmd_markread(args):
    # Marks messages as read (removes UNREAD); they stay in the inbox.
    post_json("https://gmail.googleapis.com/gmail/v1/users/me/messages/batchModify",
              {"ids": args.ids, "removeLabelIds": ["UNREAD"]})
    print(f"Marked {len(args.ids)} messages as read.")


def cmd_trash(args):
    # Moves messages to Trash (Gmail keeps them there for 30 days); nothing is erased at once.
    for i in args.ids:
        m = api(f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{i}",
                {"format": "metadata", "metadataHeaders": ["From", "Subject"]})
        line = f"{header(m, 'from')[:40]} | {header(m, 'subject')[:70]}"
        if not args.yes:
            print(f"would trash: {line}")
            continue
        post_json(f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{i}/trash", {})
        print(f"moved to Trash: {line}")


def cmd_events(args):
    start = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=args.days)
    ev = api(f"https://www.googleapis.com/calendar/v3/calendars/{urllib.parse.quote(args.calendar)}/events", {
        "timeMin": start.isoformat(), "timeMax": end.isoformat(),
        "singleEvents": "true", "orderBy": "startTime", "maxResults": 100,
    })
    items = ev.get("items", [])
    print(f"# {len(items)} events, {start:%Y-%m-%d} — {end:%Y-%m-%d}")
    for e in items:
        s = e.get("start", {})
        when = s.get("dateTime", s.get("date", ""))[:16].replace("T", " ")
        who = ", ".join(a.get("email", "") for a in e.get("attendees", [])[:5])
        print(f"{when}  {e.get('summary', '(no title)')}" + (f"  — {who}" if who else ""))


def cmd_logout(_):
    for f in (TOKEN, CLIENT):
        if f.exists():
            f.unlink()
    print("Token and client file deleted. Also remove the app's access in the Google account settings.")


def msg_id(value):
    # Gmail message ids are short hex strings; anything else must not reach a URL path.
    if not re.fullmatch(r"[A-Za-z0-9_-]{6,64}", value):
        raise argparse.ArgumentTypeError(f"not a Gmail message id: {value!r}")
    return value


def main():
    p = argparse.ArgumentParser(description="Second Google account (mail and read-only calendar) for PersonalOS")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("setup")
    s.add_argument("path")
    sub.add_parser("auth")
    sub.add_parser("status")
    sub.add_parser("logout")
    m = sub.add_parser("mail")
    m.add_argument("--hours", type=float)
    m.add_argument("--query")
    m.add_argument("--max", type=int, default=25)
    r = sub.add_parser("read")
    r.add_argument("id", type=msg_id)
    a = sub.add_parser("attachments")
    a.add_argument("id", type=msg_id)
    a.add_argument("--out")
    ar = sub.add_parser("archive")
    ar.add_argument("--query", required=True)
    ar.add_argument("--read", action="store_true")
    ar.add_argument("--max", type=int, default=20000)
    ar.add_argument("--sample", type=int, default=12)
    ar.add_argument("--yes", action="store_true")
    un = sub.add_parser("unsubscribe")
    un.add_argument("senders", nargs="+")
    un.add_argument("--yes", action="store_true")
    dr = sub.add_parser("draft")
    g = dr.add_mutually_exclusive_group(required=True)
    g.add_argument("--reply-to", type=msg_id)
    g.add_argument("--to")
    dr.add_argument("--subject")
    dr.add_argument("--text-file", required=True)
    dr.add_argument("--attach", action="append", help="file to attach; repeat for several")
    dr.add_argument("--send", action="store_true")
    mr = sub.add_parser("markread")
    mr.add_argument("ids", nargs="+", type=msg_id)
    tr = sub.add_parser("trash")
    tr.add_argument("ids", nargs="+", type=msg_id)
    tr.add_argument("--yes", action="store_true")
    e = sub.add_parser("events")
    e.add_argument("--days", type=int, default=1)
    e.add_argument("--calendar", default="primary")
    args = p.parse_args()
    globals()[f"cmd_{args.cmd}"](args)


if __name__ == "__main__":
    main()
