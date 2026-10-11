# iMessage Exporter

Save an iMessage conversation as a text file. You run it in Terminal — no code
editor, no installing anything.

## Open Terminal in this folder

1. Unzip this folder, wherever you like.
2. Press Cmd+Space, type `Terminal`, hit Return.
3. Type `cd ` (with the space), drag the folder onto the Terminal window to copy the file path.
4. hit Return

Check Python is there:

```
python3 --version
```
Should say the version installed on device.
However, if it says `command not found`, install

Apple's developer tools:

```
xcode-select --install
```

Click Install in the dialog, agree, and wait a few minutes. Then check the
version again (trust, it won't take hours).

(This takes about 2.4 GB)

## Let it read your messages

1. Open System Settings > Privacy & Security > Full Disk Access.
2. Type you passcode.
3. Go to Applications.
4. Find the terminal app and select it.
3. Quit the terminal and reopen it.

## Export one person

```
python3 export_message_thread.py "+15551234567"
```

Use their phone number as `+1XXXXXXXXXX`, or the email they text from. If unsure,
I built the script so that it lists the closest matches so you can rerun with the
right one.

You will get `messages.txt`:

```
[ME][01-28-2026 18:04:22]: running 10 min late
[OTHER][01-28-2026 18:05:01]: all good, see you there
```

Name the file and the people if you want:

```
python3 export_message_thread.py "+15551234567" --out alex.txt --them ALEX
```

## Export everything since a date

```
python3 export_messages_since.py --since 2026-01-31
```

You get `messages_since_2026-01-31.txt`, every conversation, each line tagged
with its thread. Add `--chat "+15551234567"` to keep one thread, `--out` to name
the file.

## Notes

Text and reactions only — no photos. A reaction gets its own line, like
`[OTHER][01-28-2026 18:05:09]: Loved “running 10 min late”`. Changed and
removed reactions are kept too, in the order they happened. One-on-one threads for the first script; use the second one
for group chats.

Exports are full transcripts. Write them somewhere private:

```
python3 export_message_thread.py "+15551234567" --out ~/Documents/private/alex.txt
```
