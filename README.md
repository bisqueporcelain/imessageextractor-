# iMessage Thread Exporter

Export one iMessage conversation to a plain text file. Python 3 only, no dependencies.

## 1. Grant access (once)

1. Open **System Settings > Privacy & Security > Full Disk Access**.
2. Add your terminal app and switch it on.
3. Quit the terminal and reopen it.

## 2. Export a person

```
python3 export_message_thread.py "+1XXXXXXXXXX"
```

Pass their phone number as `+1XXXXXXXXXX`, or the Apple ID email they text from.
Open the conversation in Messages and click the name at the top to see which one
they use. Guess if you want — if nothing matches, the script prints every thread
that looks close, so copy the exact value and rerun.

Options:

```
python3 export_message_thread.py "them@example.com" --out thread.txt
python3 export_message_thread.py "+1XXXXXXXXXX" --me ME --them ALEX
```

Output is one message per line:

```
[ME][01-31-2026 18:04:22]: <message text>
```

Attachments and reactions are skipped. Works on one-on-one threads, not group chats.

## 3. Export everything since a date

```
python3 export_messages_since.py --since 2026-01-31
python3 export_messages_since.py --since 2026-01-31 --chat "+1XXXXXXXXXX" --out january.txt
```

Without `--chat` this covers every conversation and tags each line with its thread.

## Keep your exports private

`.gitignore` already excludes databases and exported text. Store exports outside
this folder, and never commit or share `chat.db` — it holds your entire message
history.
