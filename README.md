# iMessage Thread Exporter

Export your iMessage conversations to plain text files. Python 3 only, no dependencies.

Two scripts:

| Script | Exports |
| --- | --- |
| `export_message_thread.py` | one person's entire thread |
| `export_messages_since.py` | everything sent on or after a date |

## Setup (once)

1. Open **System Settings > Privacy & Security > Full Disk Access**.
2. Add your terminal app and switch it on.
3. Quit the terminal and reopen it.

Both scripts read `~/Library/Messages/chat.db` (your live Messages database) and
never write to it.

---

## Export one person

```
python3 export_message_thread.py "+15551234567"
```

### Input

| | |
| --- | --- |
| **Required** | the person's phone number as `+1XXXXXXXXXX`, or the Apple ID email they text from |
| **Where to find it** | open the conversation in Messages and click the name at the top |
| **Wrong guess?** | the script prints every thread that looks close — copy the exact value and rerun |

| Flag | Default | Does |
| --- | --- | --- |
| `--out FILE` | `messages.txt`, in the folder you run from | write to a different file |
| `--me LABEL` | `ME` | label your own messages |
| `--them LABEL` | `OTHER` | label their messages |
| `--db PATH` | `~/Library/Messages/chat.db` | read a copied database instead |

### Output

One text file, oldest message first, one message per line:

```
[ME][01-28-2026 18:04:22]: running 10 min late
[OTHER][01-28-2026 18:05:01]: all good, see you there
[ME][01-31-2026 09:12:40]: thanks again for yesterday
```

Each line is `[WHO][MM-DD-YYYY HH:MM:SS]: text`, timestamped in your local time
zone. Newlines inside a message collapse to spaces, so one line always equals
one message.

Text only. The export leaves out photos and attachments, and tapback reactions
like "Loved an image". Expect fewer lines than the conversation looks like it
has — a thread of 5,484 rows exported 4,408 actual messages.

Use it on one-on-one threads. For group chats, see the next script.

### Example

```
python3 export_message_thread.py "them@example.com" --out alex.txt --them ALEX
```

```
Wrote 4408 messages to alex.txt
```

Pass a number that matches nothing and it costs you nothing:

```
python3 export_message_thread.py "7345551234"
```

```
No messages found for 7345551234
Did you mean one of these?
  +17345551234
```

---

## Export everything since a date

```
python3 export_messages_since.py --since 2026-01-31
```

### Input

| Flag | Required | Default | Does |
| --- | --- | --- | --- |
| `--since YYYY-MM-DD` | yes | — | cutoff date, inclusive, local time |
| `--chat ID` | no | every chat | limit to one thread — phone number, email, or group name |
| `--out FILE` | no | `messages_since_<date>.txt` | write to a different file |
| `--db PATH` | no | `~/Library/Messages/chat.db` | read a copied database instead |

### Output

Across every conversation, each line carries its thread first:

```
[Weekend Plans][+15551234567][01-31-2026 00:04:57]: who's driving
[+15559876543][ME][01-31-2026 08:15:02]: on my way
[chat690605654418425887][ME][01-31-2026 09:03:23]: sent
```

Each line is `[THREAD][WHO][MM-DD-YYYY HH:MM:SS]: text`. The thread shows the
group's name when it has one, the other person's number or email for a
one-on-one, and a raw `chat<digits>` id for an unnamed group.

Add `--chat` and the thread tag drops, since every line belongs to that thread:

```
python3 export_messages_since.py --since 2026-01-31 --chat "Weekend Plans" --out january.txt
```

```
Fetched 23 messages on/after 2026-01-31 from /Users/you/Library/Messages/chat.db
Writing to january.txt ...
Done. Wrote 23 messages to january.txt
```

Pass `--chat` any thread value the full export prints — a group name, a
`chat<digits>` id, or one person's number.

Senders show as raw numbers here. Name the ones you care about by editing
`HANDLE_LABELS` at the top of the script:

```python
HANDLE_LABELS = {"+15551234567": "ALEX"}
```

Your own messages always read `ME`. This script applies the same text-only
filtering as the first one.

---

## Keep your exports private

An export is a full transcript of a private conversation, and `chat.db` holds
your entire message history. Write exports somewhere outside this folder:

```
python3 export_message_thread.py "+15551234567" --out ~/Documents/private/alex.txt
```

`.gitignore` already excludes databases and text exports, so git won't pick them
up by accident.
