# First setup

Do the steps in order; each one works without the next. Everything that involves a password, a code or a key is done **by you in your own terminal**, not by the assistant.

## 1. The folder and the memory

```bash
cd personalos
cp -R vault-template vault          # vault/ is in .gitignore
git status                          # vault/ must not appear here
```

If you keep the repository in git, keep it local or in a private remote you control. Make an encrypted backup of `vault/` somewhere outside this computer.

## 2. Settings outside the repository

```bash
mkdir -p ~/.config/personalos && chmod 700 ~/.config/personalos
cp config.example/config.json config.example/net.env ~/.config/personalos/
chmod 600 ~/.config/personalos/*
```

Edit `~/.config/personalos/config.json`:

- `owner_name` — how the assistant refers to you to other people;
- `assistant_signature` — appended to every message the assistant sends from your accounts (it also lets the Telegram listener tell its own messages from yours);
- `telegram.inbox_chat_id`, `telegram.triggers`, `telegram.skip_chats` — see step 5;
- `telegram_bot.description` — only if you create a bot.

Another location: set `PERSONALOS_CONF_DIR` for all tools.

## 3. The rules

Open `CLAUDE.md` and replace the placeholders in `<angle brackets>`: your name, the language, the signature. Optionally copy `templates/project-chat-CLAUDE.md` to `~/.claude/CLAUDE.md` so every project chat on this computer knows how to reach the main chat and the decision queue.

## 4. First conversation

Open Claude Code in this folder and say: "Let's start onboarding." The chat runs interview 0 from `onboarding/interviews.md`, fills `core.md` and `now.md`, and lists the next interviews in `now.md`.

## 5. Connections (each optional)

**Calendar and mail.** Turn on the Google Calendar and Gmail connectors in the Claude app. In `vault/now.md`, section "Connections", write what the assistant may read daily and which chats or senders it must never open.

**Telegram (your own account).**

```bash
python3 -m venv ~/.config/personalos/tg-venv
~/.config/personalos/tg-venv/bin/pip install telethon
python3 tools/telegram/telegram.py login     # api_id and api_hash from my.telegram.org
python3 tools/telegram/telegram.py mkgroup "Assistant inbox"   # optional: your private task group
```

Put the printed group id into `telegram.inbox_chat_id`. The trigger words (`telegram.triggers`) let you address the assistant from any chat, e.g. a message starting with "Claude,". Chats in `telegram.skip_chats` are never opened by `recent`.

**The assistant's own bot (optional).** Create a bot with BotFather, then write `{"token": "…"}` into `~/.config/personalos/telegram_bot.json` (mode 600) and run `python3 tools/telegram/bot.py setup`.

**A second Google account.** In Google Cloud Console create an OAuth client of type "Desktop app" with the Gmail and Calendar APIs enabled, download the JSON, then:

```bash
python3 tools/google/work.py setup ~/Downloads/client_secret_….json
python3 tools/google/work.py auth            # sign in in the browser
```

**An IMAP mailbox.**

```bash
python3 tools/mail/imap_mail.py --account main setup    # host, address, password
python3 tools/mail/imap_mail.py --account main folders
```

**Network monitor (optional).** Edit `~/.config/personalos/net.env`, then `nohup tools/net/monitor.sh &`. The heartbeat and self-healing parts stay off until you fill in their variables.

## 6. Daily rhythm

Tell the main chat: "Set up the daily rhythm: morning at 7, evening at 19, reply checks every two hours." It writes the times into `vault/now.md`, creates the schedules from `routines/restore.md` and checks the actual fire times. Schedules live only in the current chat; the morning routine renews them.

## 7. Check

- `git status` does not show `vault/` or anything from `~/.config/personalos/`.
- `python3 tools/telegram/telegram.py status`, `python3 tools/google/work.py status` answer.
- The next morning you get a plan of no more than three tasks and the numbered decisions.
