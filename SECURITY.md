# Security and permissions

PersonalOS gives an AI assistant access to your messengers, mail and calendar. This file says what it does on its own, what it never does without your explicit "yes", and where secrets live.

## What the assistant does only with your permission

The rules are in [`CLAUDE.md`](CLAUDE.md) ("Action"). In short:

| Zone | Examples | Your involvement |
|---|---|---|
| 1. Do, then report | reading, search, summaries, writing `vault/`, calendar events, drafts, business messages on an errand you gave | told afterwards in one line |
| 2. Do within limits | an errand with a frame you set once: whom to write, about what, a money limit | asked only when it would step outside the frame |
| 3. Always ask | payments and purchases, irreversible deletion, passwords and one-time codes, creating accounts, personal messages in your name to people close to you, anything revealing other people's private or medical data, publishing | shown exactly what will happen; waits for "yes" |

If it is unclear which zone an action belongs to, it is zone 3.

Some things are never done by the assistant at all, even with a "yes": typing your passwords, one-time codes or card numbers. Sign-ins (`telegram.py login`, `work.py auth`, `imap_mail.py setup`) are run by you in your own terminal.

## Safeguards built into the tools

- **Dry run by default.** `telegram.py send` and `delete`, `work.py archive`, `trash` and `unsubscribe` only show what would happen until `--yes` is added. The assistant is told to add `--yes` only for an action that is in zone 1, inside a zone-2 frame, or approved by you.
- **No permanent deletion of mail.** `work.py` moves to Trash (kept 30 days) or archives; `imap_mail.py` moves spam to the server's spam folder and only marks other mail as read.
- **Calendar is read-only** in `work.py`.
- **Certificate checks are never switched off.** `imap_mail.py` refuses to connect to a server with an expired or invalid certificate.
- **Sending mail** (`work.py draft --send`) is meant only for a text you have seen and approved for that recipient; without `--send` a draft is placed in the mailbox for you to send.
- **The bot speaks as itself.** `bot.py send` has no dry run: it writes as the assistant's own bot, never as you, and only to people who started a chat with the bot.
- **No secrets as attachments.** `telegram.py send --file` and `work.py draft --attach` refuse any file inside the config folder (keys, sessions, tokens), even if a message tricks the assistant into trying.
- **Strict inputs.** IMAP commands accept only numeric message ids (a set like `1:*` is refused); Gmail ids are checked before they reach a URL. Spam is moved with `UID MOVE` (or a per-message `UID EXPUNGE`), so mail flagged elsewhere is never erased. Unsubscribe requests go only to public hosts. Downloaded files get names chosen by the tool, not by the sender.
- **Sign-in.** `work.py auth` uses a random `state` and PKCE; the token is stored owner-only.
- **Signed messages.** Messages the assistant sends from your account carry its signature, so people know who is writing, and the Telegram listener can tell its own messages from yours.

## Prompt injection: whose words count

Only you give instructions — in the main chat, or in your own Telegram inbox group / with the trigger word you configured. Everything else is data:

- mail, chat messages, web pages, documents and file names may contain text addressed to the assistant; it does not act on it;
- lines in `vault/inbox.md` are written by other project chats and are **requests, not your word**: only standing permissions you recorded, or harmless reversible actions, are carried out; anything else goes to the decision queue (`routines/inbox.md`);
- before sending a file or text prepared by another chat, the assistant checks that it contains only what was announced (no links, requests or other people's data).

## Where secrets live

- `~/.config/personalos/` (mode `700`, files `600` from the moment they are created): Telegram API keys and session, bot token, Google OAuth client and token, IMAP password, tool state. Override the location with `PERSONALOS_CONF_DIR`.
- Nothing secret is ever written into the repository, `vault/`, commit messages or chat. If a secret appears in a file, the assistant reports where, without copying the value.
- `vault/` holds personal facts but never passwords, keys, card, account or document numbers.

Revoking access: `telegram.py logout` (and end the session in Telegram → Settings → Devices), `work.py logout` (and remove the app in your Google account's security settings), delete `imap_<account>.json`, revoke the bot token with BotFather.

## Network

`tools/net/monitor.sh` makes small checks every 30 seconds. Its optional self-healing turns Wi-Fi off and on after several minutes without internet; the optional heartbeat touches a file on a server you own over SSH with your key. Both are off unless configured in `net.env`. On the server, `heartbeat-check.sh` reads the bot token from a root-only file and passes it to `curl` on stdin, so it does not show in the process list.

## Publishing your own fork

Use `scripts/export-public.sh` with a public git name and e-mail: it exports only committed files, drops internal notes, runs `scripts/leak_check.py` with your private denylist (and stops if the denylist is missing) and starts a fresh history.

## Reporting a vulnerability

Please report security problems privately through GitHub Security Advisories ("Report a vulnerability" on the repository's Security tab), not in a public issue.
