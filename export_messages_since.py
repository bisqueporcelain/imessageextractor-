"""
Export iMessage history from a cutoff date onwards.

  python3 export_messages_since.py --since 2026-10-01
  python3 export_messages_since.py --since 2026-10-01 --chat "+1XXXXXXXXXX" --out october.txt

Reuses the timestamp + attributedBody decoding from export_message_thread.py.
"""

from __future__ import annotations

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

# optional: map a handle to a display name, e.g. {"+1XXXXXXXXXX": "ALEX"}
# unmapped handles are written as the raw phone number or email
HANDLE_LABELS = {}
USER_LABEL = "ME"


def copy_database(source: Path, workdir: Path) -> Path:
    """Copy the database aside so Messages can keep writing to the original."""
    target = workdir / "chat.db"
    shutil.copy2(source, target)
    for suffix in ("-wal", "-shm"):
        sidecar = source.with_name(source.name + suffix)
        if sidecar.exists():
            shutil.copy2(sidecar, target.with_name(target.name + suffix))
    return target


def apple_timestamp_to_datetime(rawtime):
    """converts imessage timestamp to python datetime."""
    if rawtime is None:
        return None

    # Takes into acct nanoseconds
    if rawtime > 10**12:
        seconds_since_apple_epoch = rawtime / 1_000_000_000
    else:
        seconds_since_apple_epoch = rawtime

    return datetime.fromtimestamp(seconds_since_apple_epoch + APPLE_UNIX_EPOCH_DIFF).astimezone()


def datetime_to_apple_timestamp(dt: datetime) -> int:
    """inverse of the above, in nanoseconds, for use in WHERE clauses."""
    return int((dt.timestamp() - APPLE_UNIX_EPOCH_DIFF) * 1_000_000_000)


def decode_attributed_body(blob):
    """
    pulls the message text out of the attributedBody blob.
    newer macos versions leave the text column empty and only store it here.
    """
    if not blob:
        return ""

    parts = blob.split(b"NSString")
    if len(parts) < 2:
        return ""

    # skip the bytes between the class name and the length
    chunk = parts[1][5:]
    if not chunk:
        return ""

    # length is 1 byte, or 0x81 + 2 bytes / 0x82 + 4 bytes for long messages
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


def message_text(text, attributed_body):
    body = text or decode_attributed_body(attributed_body)
    return body.replace(ATTACHMENT_PLACEHOLDER, " ").strip()


# associated_message_type for tapbacks: 2000-2007 add one, 3000-3007 remove it
REACTIONS = {
    2000: "Loved",
    2001: "Liked",
    2002: "Disliked",
    2003: "Laughed at",
    2004: "Emphasized",
    2005: "Questioned",
}
REMOVED_REACTIONS = {
    3000: "a heart",
    3001: "a like",
    3002: "a dislike",
    3003: "a laugh",
    3004: "an emphasis",
    3005: "a question mark",
    3006: "an emoji reaction",
    3007: "a sticker",
}


def describe_reaction(kind, reaction_text, original_found, original_text):
    """Turn a tapback row into a line like: Loved “see you there”."""
    if not original_found:
        target = "a message"
    elif original_text:
        target = "“" + original_text + "”"
    else:
        target = "an attachment"

    if kind >= 3000:
        return f"Removed {REMOVED_REACTIONS.get(kind, 'a reaction')} from {target}"
    if kind == 2006 and reaction_text.startswith("Reacted ") and " to " in reaction_text:
        # custom emoji tapbacks store the emoji in the text: Reacted 🔥 to “...”
        emoji = reaction_text[len("Reacted "):reaction_text.index(" to ")]
        return f"Reacted {emoji} to {target}"
    if kind == 2007:
        return f"Reacted with a sticker to {target}"
    return f"{REACTIONS.get(kind, 'Reacted to')} {target}"


def fetch_messages(chat_db_path: Path, since: datetime, chat_identifier: str | None):
    """
    Pull every message at or after `since`, optionally limited to one chat thread.
    Returns a list of dicts: datetime, is_from_me, sender, chat, text.
    """
    conn = sqlite3.connect(f"file:{chat_db_path}?mode=ro", uri=True)
    cur = conn.cursor()

    sql = """
        SELECT
            m.date,
            m.is_from_me,
            COALESCE(h.id, 'me') AS handle_id,
            c.chat_identifier,
            COALESCE(c.display_name, '') AS display_name,
            m.text,
            m.attributedBody,
            COALESCE(m.associated_message_type, 0), m.associated_message_guid,
            o.guid, o.text, o.attributedBody
        FROM message m
        JOIN chat_message_join cmj ON m.rowid = cmj.message_id
        JOIN chat c ON cmj.chat_id = c.rowid
        LEFT JOIN handle h ON m.handle_id = h.rowid
        -- a tapback points at its message as "p:0/<guid>" or "bp:<guid>"
        LEFT JOIN message o ON o.guid = SUBSTR(
            m.associated_message_guid,
            MAX(INSTR(m.associated_message_guid, '/'), INSTR(m.associated_message_guid, ':')) + 1
        )
        WHERE m.date >= ?
          -- 0 is a real message; 2000-2007 and 3000-3007 are tapbacks
          AND (COALESCE(m.associated_message_type, 0) = 0
               OR m.associated_message_type BETWEEN 2000 AND 2007
               OR m.associated_message_type BETWEEN 3000 AND 3007)
    """
    params = [datetime_to_apple_timestamp(since)]

    if chat_identifier:
        # accept whatever the all-chats export shows: group name, chat id, or handle
        sql += " AND (c.chat_identifier = ? OR c.display_name = ? OR h.id = ?)"
        params.extend([chat_identifier] * 3)

    sql += " ORDER BY m.date ASC, m.rowid ASC"
    cur.execute(sql, params)

    messages = []
    for (raw_date, is_from_me, handle_id, chat_id, display_name, text, attributed_body,
         kind, target, original_guid, original_text, original_body) in cur:
        text = message_text(text, attributed_body)

        if kind:
            original = message_text(original_text, original_body)
            text = describe_reaction(kind, text, original_guid is not None, original)

        if not text:
            continue

        if is_from_me:
            sender_label = USER_LABEL
        else:
            sender_label = HANDLE_LABELS.get(handle_id, handle_id)

        messages.append(
            {
                "datetime": apple_timestamp_to_datetime(raw_date),
                "is_from_me": bool(is_from_me),
                "sender": sender_label,
                "chat": display_name or chat_id,
                "text": text or "",
            }
        )

    conn.close()
    return messages


def format_text(msg: dict, include_chat: bool) -> str:
    dt = msg["datetime"]
    if not dt:
        return ""

    timestamp = dt.strftime("%m-%d-%Y %H:%M:%S")
    # flatten newlines
    text = (msg["text"] or "").replace("\n", " ")

    if include_chat:
        return f"[{msg['chat']}][{msg['sender']}][{timestamp}]: {text}"
    return f"[{msg['sender']}][{timestamp}]: {text}"


def main():
    parser = argparse.ArgumentParser(description="Export iMessages from a date onwards.")
    parser.add_argument("--since", required=True, help="cutoff date, YYYY-MM-DD (local time, inclusive)")
    parser.add_argument("--chat", default=None, help="limit to one chat_identifier (phone/email/group id)")
    parser.add_argument("--out", default=None, help="output path (default messages_since_<date>.txt)")
    parser.add_argument("--db", default=str(LIVE_DB), help="path to a chat.db")
    args = parser.parse_args()

    since = datetime.strptime(args.since, "%Y-%m-%d").astimezone()
    db_path = Path(args.db)
    if not db_path.exists():
        sys.exit(f"No database at {db_path}")

    out_path = Path(args.out) if args.out else Path(f"messages_since_{args.since}.txt")

    with tempfile.TemporaryDirectory() as workdir:
        try:
            snapshot = copy_database(db_path, Path(workdir))
        except PermissionError:
            sys.exit(
                f"Cannot read {db_path}. Grant your terminal Full Disk Access, "
                "then quit and reopen it."
            )
        messages = fetch_messages(snapshot, since, args.chat)

    total = len(messages)
    print(f"Fetched {total} messages on/after {since:%Y-%m-%d} from {db_path}")

    if total == 0:
        print("no messages in that range")
        return

    # only tag the chat when the export spans more than one thread
    include_chat = args.chat is None

    written = 0
    print(f"Writing to {out_path} ...")

    with out_path.open("w", encoding="utf-8") as f:
        for i, msg in enumerate(messages, start=1):
            line = format_text(msg, include_chat)
            if not line:
                continue

            f.write(line + "\n")
            written += 1

            if i % 500 == 0 or i == total:
                percent = (i / total) * 100
                print(f"\rWriting... {i}/{total} messages ({percent:5.1f}%)", end="", flush=True)

    print()
    print(f"Done. Wrote {written} messages to {out_path}")


if __name__ == "__main__":
    main()
