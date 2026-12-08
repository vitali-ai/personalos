# Start of the month — recurring tasks

<!-- Template. Replace everything in <angle brackets> with your own case, or delete the
     sections you do not need. Keep names, chat ids and addresses in vault/, not here:
     this file only points to them. -->

Runs inside the morning and evening rhythm from the 1st to the 7th of the month, until all tasks are closed. The month's state is in `vault/plan.md`, section "Start of month". People, chats and folders for these tasks are in `vault/projects/<project>.md`. Two common shapes are below; copy the one that fits as many times as you need.

## Shape A. Collect a monthly document from someone

Example: invoices, statements, a timesheet, a report.

- <Who> usually sends <document> for last month at the start of the month, in <chat> or by mail. Sometimes they forget.
- Morning of the 1st and after: check <chat> and mail — has it arrived?
- **Evening of the 1st (in the evening rhythm), if not** — a reminder to <who> in <chat>. After that every other day, not more often, until the 7th; after the 7th — an item in `vault/queue.md`.
- When it arrives: save it into <folder outside the repository> named by the pattern already used there; never touch existing files. Analysis happens in the chat of the matching project, not in the main chat. Account and document numbers go nowhere.
- Result — up to three lines to the owner: the key figures, anything unusual, what needs a decision.

## Shape B. Relay a recurring request between two people

Example: someone reports an amount, someone else acts on it.

- In the first days of the month, ask <who knows> in <chat> for <the figure or document> for last month.
- When they answer — ask <who acts> there to do <the action>. The assistant does not contact third parties directly.
- Check after two days that <who acts> confirmed; if not — one line to the owner.

## Optional: daily spam triage of <mailbox>

Runs every morning, not only on the 1st–7th; if you use it, list it in `routines/morning.md` step 4.

Tool: `tools/mail/imap_mail.py --account <name>` — `list`, `show ID`, `spam ID…` (moves to the server's spam folder), `markread ID…`. Nothing is deleted for good. The owner enters the address and password in their own terminal (`imap_mail.py --account <name> setup`).

Order (once a day, in the morning rhythm): `list` → move obvious spam to the spam folder → show everything else to the owner in one to three lines (from whom, about what) and mark as read only what needs no action. In doubt whether it is spam — do not touch it, show it.

If the server's certificate is invalid, the tool refuses to connect. Do not switch checks off; ask the server's administrator to renew the certificate.

## Message texts (sent from the owner's account with the assistant's signature)

Send them by this routine without a separate "yes" **only if** the owner has given a standing permission for exactly these messages; record it with the date in `vault/decisions/`. Without it, every message is zone 3.

- Reminder (A): "<Name>, hi! Please send <document> for {month}. <ASSISTANT_SIGNATURE>"
- Request (B): "<Name>, what is <the figure> for {month}? <ASSISTANT_SIGNATURE>"
- Relay (B): "<Name>, <the figure> for {month} is {value} (from <Name> above). Please <do the action>. <ASSISTANT_SIGNATURE>"

## Limits

Do not touch money, do not pay bills. The assistant writes only to the people named in this routine, never to third parties, banks or authorities. A doubt about an amount or a recipient is a question to the owner, not a guess.
