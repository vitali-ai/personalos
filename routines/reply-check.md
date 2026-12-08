# Reply and inbox check

Runs on schedule every two hours in the PersonalOS main chat. The time is in `vault/now.md`, section "Daily rhythm". What may be read is in the same file, section "Connections".

## Steps

0. Background processes: check that the Telegram listener is alive (`pgrep -f "telegram.py listen"`); if not, start it by `routines/telegram-listen.md`. If the assistant's bot is used: `pgrep -f "bot.py poll"`; if not, start `python3 tools/telegram/bot.py poll` in the background. If the network monitor is used: `pgrep -f tools/net/monitor.sh`; if not, `nohup tools/net/monitor.sh &`. These processes disappear after the app or the computer restarts.
1. Open "Waiting for a reply" in `vault/plan.md`. For each line, check whether the answer came: mail — search by subject or sender; Telegram — the chat named in the line.
2. Incoming since the last check, if the owner allowed it in `vault/now.md`:
   - Telegram: `python3 tools/telegram/telegram.py recent --since-last --hours 14` — new messages since the previous run (the command remembers the time itself); chats never to open come from `skip_chats` in the config.
   - Mail: the inbox for the last hours without promotions and social networks.
   - Second Google account, if connected: `python3 tools/google/work.py mail --hours 1.5`.
3. Pick what matters: waits for the owner's answer or action; money, bills, deadlines; security (sign-ins, blocks); close people, if urgent; answers from "Waiting for a reply". Everything else does not matter: chatter in groups, receipts, notifications, things the owner already answered.
4. Nothing important — answer with one word, "quiet", and do nothing else.
5. Something important: one to three lines in the chat — who, what, what is needed from the owner; do what is zone 1 (a calendar event, a note in `vault/`); put an answer from "Waiting for a reply" into place and remove the line; write it into the day's journal; send a one-line phone notification. Never report the same thing twice.
6. Marking as read (personal and second account mail): a message you read that needs no attention from the owner — a receipt, a notification, an answer already put into `vault/` — mark as read; it stays in the inbox. Personal mail — remove the UNREAD label through the connector; second account — `python3 tools/google/work.py markread ID…`. Leave unread: what you reported and what waits for the owner's action; newsletters the owner reads; messages you did not open and whose topic is unclear.
7. Forwarding project questions (only if the owner enabled it in `vault/decisions/`): if in a work chat someone asked the owner a question about a project that has its own Claude chat, and the owner has not answered, prepare the question in full (text; photos via `telegram.py media … --out <scratch folder>`) and hand it to that project's chat the way your setup allows (a line in the project's own inbox file, or a message to the session if your Claude app supports it), asking it to answer into a file in the project folder. Tell the owner in one line what went where. On the next check read the answer and act by the rules in that decision.
8. Answers to the assistant (only if enabled in `vault/decisions/`): look at chats and mail where the assistant wrote in the last two days. If someone answered the assistant or addressed it, answer within the errand; money, deadlines, promises and decisions — "I will pass this to <owner>" and one line to the owner.
9. Requests from other chats: look at `vault/inbox.md` and process new lines by `routines/inbox.md`. Done — one line to the owner; this counts as "important".
10. Decision queue: in the check right after the afternoon sync of project chats (the time is in `vault/now.md`), refresh `vault/queue.md` the same way as in the morning. New items due today or tomorrow — show them by number in one to three lines; nothing new — write nothing. The owner's answer by numbers ("1 yes, 3 no") goes into the day's journal and the item leaves the queue; if the decision belongs to another chat, write it into that project's state file as `Owner's decision (date): …` and commit there.

## Limits

Answer no one and send nothing, except where the owner gave the errand in advance (steps 7 and 8, or a standing permission in `routines/inbox.md`). Do not save raw dumps of conversations; do not carry other people's personal or medical details into `vault/` without need.
