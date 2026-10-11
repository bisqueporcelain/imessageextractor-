#!/usr/bin/env python3
"""
Export one iMessage thread to a plain text file.

SETUP (once)
  1. Open System Settings > Privacy & Security > Full Disk Access.
  2. Add your terminal app (Terminal or iTerm) and switch it on.
  3. Quit and reopen the terminal.

RUN
  python3 export_message_thread.py "+1XXXXXXXXXX"
  python3 export_message_thread.py "them@example.com" --out thread.txt

PICK THE RIGHT PERSON
  Pass their phone number as +1XXXXXXXXXX, or the Apple ID email they text
  from. Open the conversation in Messages and click the name at the top to see
  which one they use. Guessing is fine -- if nothing matches, this script
  prints every thread that looks close so you can copy the exact value.

OUTPUT
  One message per line:  [ME][01-31-2026 18:04:22]: <message text>
  Attachments and reactions are skipped; only text is exported.
"""

import argparse
import shutil
import sqlite3
import sys
import tempfile
from datetime import datetime
from pathlib import Path

LIVE_DB = Path.home() / "Library" / "Messages" / "chat.db"
APPLE_UNIX_EPOCH_DIFF = 978307200
# macOS puts this placeholder where an attachment sat in the message text
ATTACHMENT_PLACEHOLDER = "\ufffc"


def copy_database(source: Path, workdir: Path) -> Path:
    """Copy the database aside so Messages can keep writing to the original."""
    target = workdir / "chat.db"
    shutil.copy2(source, target)
    for suffix in ("-wal", "-shm"):
        sidecar = source.with_name(source.name + suffix)
        if sidecar.exists():
            shutil.copy2(sidecar, target.with_name(target.name + suffix))
    return target


def to_datetime(rawtime):
    """Convert an Apple timestamp (seconds or nanoseconds) to local time."""
    if rawtime is None:
        return None
    seconds = rawtime / 1_000_000_000 if rawtime > 10**12 else rawtime
    return datetime.fromtimestamp(seconds + APPLE_UNIX_EPOCH_DIFF).astimezone()


def decode_attributed_body(blob):
    """Pull text out of the attributedBody blob, where newer macOS stores it."""
    if not blob:
        return ""

    parts = blob.split(b"NSString")
    if len(parts) < 2:
        return ""

    # Skip the bytes between the class name and the length prefix.
    chunk = parts[1][5:]
    if not chunk:
        return ""

    # Length is 1 byte, or 0x81 + 2 bytes / 0x82 + 4 bytes for long messages.
    if chunk[0] == 0x81:
        length = int.from_bytes(chunk[1:3], "little")
        start = 3
    elif chunk[0] == 0x82:
        length = int.from_bytes(chunk[1:5], "little")
        start = 5
    else:
        length = chunk[0]
        start = 1

    return chunk[start:start + length].decode("utf-8", errors="replace")


def fetch_messages(cur, identifier: str):
    """Return every text message in the thread, oldest first."""
    cur.execute(
        """
        SELECT m.date, m.is_from_me, m.text, m.attributedBody
        FROM message m
        JOIN chat_message_join cmj ON m.rowid = cmj.message_id
        JOIN chat c ON cmj.chat_id = c.rowid
        LEFT JOIN handle h ON m.handle_id = h.rowid
        WHERE (c.chat_identifier = ? OR h.id = ?)
          -- 0 is a real message; other values are tapbacks and stickers
          AND COALESCE(m.associated_message_type, 0) = 0
        ORDER BY m.date ASC
        """,
        (identifier, identifier),
    )

    messages = []
    for raw_date, is_from_me, text, attributed_body in cur:
        timestamp = to_datetime(raw_date)
        body = text or decode_attributed_body(attributed_body)
        body = body.replace(ATTACHMENT_PLACEHOLDER, " ")
        if not timestamp or not body.strip():
            continue
        messages.append((timestamp, bool(is_from_me), body.strip()))
    return messages


def suggest_identifiers(cur, identifier: str):
    """List threads whose identifier resembles what the user typed."""
    needle = "%" + "".join(ch for ch in identifier if ch.isalnum())[-7:] + "%"
    cur.execute(
        "SELECT DISTINCT chat_identifier FROM chat WHERE chat_identifier LIKE ? "
        "ORDER BY chat_identifier LIMIT 10",
        (needle,),
    )
    return [row[0] for row in cur.fetchall()]


def format_line(timestamp, is_from_me, body, me_label, them_label):
    who = me_label if is_from_me else them_label
    when = timestamp.strftime("%m-%d-%Y %H:%M:%S")
    return f"[{who}][{when}]: " + body.replace("\n", " ")


def main():
    parser = argparse.ArgumentParser(
        description="Export one iMessage thread to a text file."
    )
    parser.add_argument("identifier", help="phone number (+1XXXXXXXXXX) or Apple ID email")
    parser.add_argument("--out", type=Path, help="output file (default: messages.txt)")
    parser.add_argument("--db", type=Path, default=LIVE_DB, help="path to a chat.db")
    parser.add_argument("--me", default="ME", help="label for your messages")
    parser.add_argument("--them", default="OTHER", help="label for their messages")
    args = parser.parse_args()

    if not args.db.exists():
        sys.exit(f"No database at {args.db}")

    output = args.out or Path("messages.txt")

    with tempfile.TemporaryDirectory() as workdir:
        try:
            snapshot = copy_database(args.db, Path(workdir))
        except PermissionError:
            sys.exit(
                f"Cannot read {args.db}. Grant your terminal Full Disk Access, "
                "then quit and reopen it."
            )

        conn = sqlite3.connect(f"file:{snapshot}?mode=ro", uri=True)
        try:
            messages = fetch_messages(conn.cursor(), args.identifier)
            if not messages:
                matches = suggest_identifiers(conn.cursor(), args.identifier)
                print(f"No messages found for {args.identifier}")
                if matches:
                    print("Did you mean one of these?")
                    for match in matches:
                        print(f"  {match}")
                return
        finally:
            conn.close()

    with output.open("w", encoding="utf-8") as f:
        for timestamp, is_from_me, body in messages:
            f.write(format_line(timestamp, is_from_me, body, args.me, args.them) + "\n")

    print(f"Wrote {len(messages)} messages to {output}")


if __name__ == "__main__":
    main()
