# PersonalOS

A personal operating system that runs on [Claude Code](https://claude.com/claude-code): one main AI chat that knows your life from plain Markdown files, plans your day, watches your inbox and messengers, and acts on your behalf within rules you set.

There is no server and no database. The engine is a folder of instructions (`CLAUDE.md`, `routines/`), a few small scripts (`tools/`) and your private memory (`vault/`), which never leaves your machine unless you send it somewhere.

## Who it is for

- People who already use Claude Code and want it to act as an assistant, advisor and mentor across their whole life, not one project at a time.
- People who run several projects, each with its own Claude chat, and want one place that coordinates them and asks for decisions in one queue.
- People comfortable with a terminal: setup takes an evening, and some steps (sign-ins, keys) are done by hand on purpose.

## How it works

### One main chat

You open Claude Code in this folder and keep that chat as the **main chat**. It is the single entry point: you talk to it by voice or text, it reads the right files before answering, does what it can itself and asks only about what is genuinely yours to decide. Project work still happens in each project's own chat; the main chat coordinates and does not write project code.

### Memory in `vault/`

Claude keeps nothing between sessions except what is written down. So the main chat maintains `vault/` itself:

| File | What it holds |
|---|---|
| `vault/core.md` | One-page passport: the most important facts about you. Always in context. |
| `vault/now.md` | Current focus, open questions, daily rhythm settings, connected services. Always in context. |
| `vault/plan.md` | One to-do list: dates, this week, "waiting for a reply". The basis of the morning plan. |
| `vault/queue.md` | **The decision queue**: everything that waits for your word or your hands, numbered. |
| `vault/inbox.md` | Requests from other project chats to the main chat. |
| `vault/life/`, `people/`, `projects/` | Knowledge by area: work, health, money, goals; people; one file per project. |
| `vault/journal/` | One file per day: plan, what happened, evening summary. |
| `vault/decisions/` | Significant decisions: context, options, choice, reason. |

`vault/` is in `.gitignore`. Start from the empty skeleton in [`vault-template/`](vault-template/).

### Daily rhythm

Scheduled tasks in the main chat run the steps written in `routines/`:

- **Morning** ([`routines/morning.md`](routines/morning.md)) — reads the plan, calendar, overnight mail and messages, refreshes the decision queue and proposes at most three main tasks for the day, with numbered decisions you can answer in one line.
- **Reply check** every two hours ([`routines/reply-check.md`](routines/reply-check.md)) — looks for answers you are waiting for and for anything important in mail and messengers; says "quiet" when there is nothing.
- **Evening** ([`routines/evening.md`](routines/evening.md)) — what got done, what did not and why; updates the plan.
- **Start of month** ([`routines/month-start.md`](routines/month-start.md)) — a template for recurring monthly tasks (collecting documents, relaying requests).

Schedules in Claude Code live only inside the current chat and expire; [`routines/restore.md`](routines/restore.md) is the registry that lets a new chat (or another model) bring every recurring process back.

### One decision queue

Everything that needs you — a payment above the agreed limit, a message to a new person, a choice between real options — goes into one numbered list, `vault/queue.md`, collected from the main chat's own questions and from lines `Waiting for owner: …` that project chats write into their state files. You answer with numbers: "1 yes, 3 no, 4 the second option". Nothing waits silently in some chat you are not looking at.

### Autonomy zones

External actions fall into three zones (see [`CLAUDE.md`](CLAUDE.md) and [`SECURITY.md`](SECURITY.md)):

1. **Do, then report** — search, reading, summaries, `vault/` files, calendar, drafts, and messages on an errand you gave ("ask the clinic" means "write and ask").
2. **Do within limits** — you set the frame once (who, about what, how much money), the assistant stays inside it.
3. **Always ask** — payments and purchases, irreversible deletion, passwords and codes, new accounts, personal messages to people close to you, anything that reveals other people's private data, publishing. If in doubt, it is zone 3.

### Requests from other chats

Claude sessions cannot message each other. A project chat that needs the main chat (send a Telegram message, add an event, ask you something) appends one line to `vault/inbox.md`. The main chat treats such a line as a **request, not your word**: it runs it only if it is covered by a standing permission or is harmless and reversible; everything else goes to the decision queue. See [`routines/inbox.md`](routines/inbox.md) and the template for project chats in [`templates/project-chat-CLAUDE.md`](templates/project-chat-CLAUDE.md).

## What is in the box

```
CLAUDE.md                     rules for the main chat (a template: fill in your details)
routines/                     step-by-step processes run on schedule
tools/telegram/telegram.py    your own Telegram account: read, search, listen, send on request
tools/telegram/bot.py         the assistant's own Telegram bot (optional)
tools/google/work.py          a second Google account: mail and calendar via your own OAuth client
tools/mail/imap_mail.py       any IMAP mailbox: list, read, move spam, mark read
tools/net/                    connectivity monitor with optional off-site heartbeat
tools/_config.py              reads settings from a file outside the repository
config.example/               example settings to copy to ~/.config/personalos/
vault-template/               empty memory structure with placeholder examples
onboarding/                   first setup and the interview plan
templates/                    rules to give your project chats
SECURITY.md                   what the system does only with your permission
scripts/leak_check.py         check before publishing your own fork
```

All scripts use only the Python standard library, except `telegram.py`, which needs [Telethon](https://github.com/LonamiWebs/Telethon).

## Quick start

```bash
git clone <this repository> personalos
cd personalos
cp -R vault-template vault
mkdir -p ~/.config/personalos && chmod 700 ~/.config/personalos
cp config.example/config.json config.example/net.env ~/.config/personalos/
```

1. Edit `~/.config/personalos/config.json` (your name, the assistant's signature, chat ids) and the placeholders in `CLAUDE.md`.
2. Open Claude Code in the folder and say: "Let's start onboarding." The chat runs interview 0 ([`onboarding/interviews.md`](onboarding/interviews.md)) and fills `vault/`.
3. Connect what you need, one at a time ([`onboarding/setup.md`](onboarding/setup.md)): calendar and mail connectors in the Claude app, then optionally Telegram, a second Google account, IMAP mail. Every sign-in is done by you in your own terminal; keys stay in `~/.config/personalos/`.
4. Ask the chat to set up the daily rhythm. It creates the schedules from `routines/restore.md` and writes the times into `vault/now.md`.

## Privacy

- `vault/` and `~/.config/personalos/` are yours. Do not push `vault/` to any remote, public or private, unless you mean to.
- The engine (everything except `vault/`) must stay free of personal data so it can be shared. Before publishing a fork, run `python3 scripts/leak_check.py` with your own denylist.

## License

MIT — see [`LICENSE`](LICENSE).
