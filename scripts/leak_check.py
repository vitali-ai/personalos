#!/usr/bin/env python3
"""Leak check for the public part of this repository.

Scans every tracked or new (not ignored) file, except the internal files listed in
.publishignore, for things that must never be published:

  * owner-specific terms from a private denylist kept OUTSIDE the repository
    (default ~/.config/personalos-open/denylist.txt, or $LEAK_DENYLIST; one Python
    regex per line, case-insensitive). The list itself is personal, so it is never
    committed and its terms are never printed — only the line that matched;
  * '@' and the full-width '＠', t.me links, e-mail addresses;
  * digit runs longer than six (chat ids, phone numbers, account numbers);
  * home-directory paths (/Users/..., /home/...);
  * domains and IPv4 addresses that are not on the public-service allowlist below;
  * things shaped like secrets (long hex/base64 strings, known key prefixes);
  * any Cyrillic text (the public files are English; Cyrillic is a hint of copied notes).

Usage:
  python3 scripts/leak_check.py            check the working tree
  python3 scripts/leak_check.py --dir D    check an exported folder D instead (no git needed)
  python3 scripts/leak_check.py --all      include the internal files too
  python3 scripts/leak_check.py --require-denylist   fail if the private denylist is missing
                                                     (used by scripts/export-public.sh)

Exit code 0 = clean, 1 = something to review.
"""
import argparse
import fnmatch
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DENYLIST = Path(os.environ.get("LEAK_DENYLIST", Path.home() / ".config" / "personalos-open" / "denylist.txt"))

# Public services the tools talk to, and example domains. Anything else is reported.
ALLOWED_DOMAINS = {
    "api.telegram.org", "my.telegram.org", "telegram.org",
    "accounts.google.com", "oauth2.googleapis.com", "gmail.googleapis.com", "www.googleapis.com",
    "googleapis.com", "console.cloud.google.com",
    "www.apple.com", "apple.com", "github.com", "opensource.org", "claude.com", "claude.ai", "docs.anthropic.com",
    "www.w3.org", "example.com", "mail.example.com", "imap.example.com", "heartbeat.example.com",
}
ALLOWED_IPS = {"1.1.1.1", "127.0.0.1", "0.0.0.0"}
ALLOWED_AT = [
    re.compile(r"^@vault/"),                 # CLAUDE.md file imports
    re.compile(r"^@(your_bot|your_username|username)\b"),  # documented placeholders
    re.compile(r'^@"'),                      # shell "$@", dig @"$gw", date -d @"$t", startswith("@")
    re.compile(r"^@ARGV\b"),                 # perl
    re.compile(r"^@\]"),                     # bash arrays "${S[@]}"
    re.compile(r"^@1\.1\.1\.1\b"),           # dig @1.1.1.1 (public resolver)
    re.compile(r"^@host\b"),                 # the placeholder user@host
    re.compile(r"^@media\b"),                # CSS media queries (site/)
]

GENERIC = [
    ("fullwidth-at", re.compile("＠")),
    ("at-sign", re.compile(r"@")),
    ("t.me", re.compile(r"\bt\.me/", re.I)),
    ("email", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")),
    ("long-number", re.compile(r"(?<![\w.])-?\d{7,}(?![\w])")),
    ("home-path", re.compile(r"/(Users|home)/(?!<|\$|USER\b)[\w.-]+")),
    ("secret-prefix", re.compile(r"\b(sk-[A-Za-z0-9]{10,}|ghp_[A-Za-z0-9]{10,}|AKIA[0-9A-Z]{12,}|xox[bp]-[\w-]{10,}|AIza[\w-]{20,})")),
    ("long-token", re.compile(r"\b(?=[A-Za-z0-9_-]*\d)(?=[A-Za-z0-9_-]*[A-Za-z])[A-Za-z0-9_-]{32,}\b")),
    ("cyrillic", re.compile(r"[Ѐ-ӿ]")),
]
TLDS = ("com|net|org|io|dev|app|ai|me|co|info|biz|xyz|cloud|shop|store|site|online|tech|pro|tv|cc|"
        "eu|uk|de|fr|it|es|nl|be|ch|at|se|no|fi|dk|pl|cz|sk|lt|lv|ee|ru|ua|by|kz|ge|am|il|tr|"
        "us|ca|mx|br|ar|au|nz|jp|cn|kr|in|sg|hk|ae|za|ie|pt|gr|hu|ro|bg|rs|hr|si|is|lu")
DOMAIN = re.compile(r"\b((?:[a-z0-9-]+\.)+(?:" + TLDS + r"))\b(?![.\w-]*\()", re.I)
IPV6 = re.compile(r"(?<![\w:])((?:[0-9a-f]{1,4}:){3,7}[0-9a-f]{1,4}|(?:[0-9a-f]{1,4}:){1,6}(?::[0-9a-f]{1,4}){1,6})(?![\w:])", re.I)
IPV4 = re.compile(r"\b(\d{1,3}(?:\.\d{1,3}){3})\b")
# The project's own public repository address. It is chosen by the maintainer and may
# contain a term from the private denylist; it is removed from a line before checking.
OWN_REPO = os.environ.get("LEAK_OWN_REPO", "github.com/vitali-ai/personalos")
TEXT_EXT = {".md", ".html", ".css", ".svg", ".py", ".sh", ".json", ".txt", ".env", ".example", ".toml", ".yml", ".yaml", ""}


def publish_ignore():
    f = ROOT / ".publishignore"
    if not f.exists():
        return []
    return [l.strip() for l in f.read_text().splitlines() if l.strip() and not l.startswith("#")]


def files_from_git():
    out = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-co", "--exclude-standard"],
                         capture_output=True, text=True, check=True).stdout
    return [ROOT / p for p in out.splitlines() if (ROOT / p).is_file()]


def files_from_dir(d):
    return [p for p in Path(d).rglob("*") if p.is_file() and ".git" not in p.parts]


def load_denylist():
    if not DENYLIST.exists():
        print(f"WARNING: no denylist at {DENYLIST}; owner-specific terms are NOT checked.", file=sys.stderr)
        return []
    pats = []
    for line in DENYLIST.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            pats.append(re.compile(line, re.I))
    return pats


def check_line(line, deny):
    found = []
    if OWN_REPO:
        line = line.replace(OWN_REPO, "github.com")
    for i, p in enumerate(deny):
        if p.search(line):
            found.append(f"denylist#{i + 1}")
    for name, p in GENERIC:
        for m in p.finditer(line):
            if name == "at-sign":
                tail = line[m.start():]
                if any(a.search(tail) for a in ALLOWED_AT):
                    continue
            found.append(name)
            break
    for m in DOMAIN.finditer(line):
        if m.group(1).lower() not in ALLOWED_DOMAINS:
            found.append(f"domain:{m.group(1)}")
    for m in ([] if ' d="' in line else IPV4.finditer(line)):  # SVG path data is numbers, not IPs
        ip = m.group(1)
        if ip not in ALLOWED_IPS and not ip.startswith("172.20.10."):
            found.append(f"ip:{ip}")
    for m in IPV6.finditer(line):
        found.append(f"ipv6:{m.group(1)}")
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--require-denylist", action="store_true")
    args = ap.parse_args()
    deny = load_denylist()
    if args.require_denylist and not deny:
        sys.exit(f"No denylist at {DENYLIST}: owner-specific terms cannot be checked. Stopping.")
    base = Path(args.dir).resolve() if args.dir else ROOT
    files = files_from_dir(base) if args.dir else files_from_git()
    skip = [] if args.all else publish_ignore()
    hits = 0
    checked = 0
    for f in sorted(files):
        rel = f.relative_to(base).as_posix()
        if any(fnmatch.fnmatch(rel, s) or rel.startswith(s.rstrip("/") + "/") for s in skip):
            continue
        if rel == "scripts/leak_check.py":
            continue  # the patterns above would match themselves
        if f.suffix not in TEXT_EXT and not f.name.endswith(".example") and f.name != "LICENSE":
            print(f"{rel}: file type not scanned ({f.suffix}), review by hand")
            hits += 1
            continue
        try:
            text = f.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            print(f"{rel}: binary file, review by hand")
            hits += 1
            continue
        checked += 1
        for n, line in enumerate(text.splitlines(), 1):
            found = check_line(line, deny)
            if found:
                hits += 1
                print(f"{rel}:{n}: [{', '.join(sorted(set(found)))}] {line.strip()[:160]}")
    print(f"# files checked: {checked}, lines to review: {hits}, denylist terms: {len(deny)}")
    sys.exit(1 if hits else 0)


if __name__ == "__main__":
    main()
