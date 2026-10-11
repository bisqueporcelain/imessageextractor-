#!/bin/bash
# Double-click this file to export an iMessage conversation.

cd "$(dirname "$0")" || exit 1

echo "iMessage Exporter"
echo "-----------------"
echo

# Find Python.
PYTHON=""
for candidate in python3 /usr/bin/python3 /usr/local/bin/python3 /opt/homebrew/bin/python3; do
    if command -v "$candidate" >/dev/null 2>&1; then
        PYTHON="$candidate"
        break
    fi
done

if [ -z "$PYTHON" ]; then
    echo "Python isn't installed yet."
    echo
    echo "A dialog will open now. Click Install, agree, and wait a few minutes."
    echo "Then close this window and double-click Export Messages again."
    echo
    xcode-select --install 2>/dev/null
    echo "Press Return to close."
    read -r _
    exit 1
fi

echo "Who do you want to export?"
echo "Enter their phone number like +15551234567, or the email they text from."
echo
printf "Phone number or email: "
read -r WHO

if [ -z "$WHO" ]; then
    echo
    echo "Nothing entered. Close this window and try again."
    read -r _
    exit 1
fi

# Name the file after them, with anything awkward stripped out.
SAFE=$(printf '%s' "$WHO" | tr -cd 'A-Za-z0-9@.+_-')
OUTPUT="$HOME/Desktop/Messages $SAFE.txt"

echo
echo "Working..."
echo

"$PYTHON" export_message_thread.py "$WHO" --out "$OUTPUT"
STATUS=$?

echo
if [ $STATUS -ne 0 ]; then
    echo "Messages won't let this read your conversations yet."
    echo
    echo "System Settings will open now:"
    echo "  1. Find Terminal in the list and switch it on."
    echo "  2. Quit Terminal completely (Cmd+Q)."
    echo "  3. Double-click Export Messages again."
    echo
    open "x-apple.systempreferences:com.apple.preference.security?Privacy_AllFilesAccess" 2>/dev/null
elif [ -f "$OUTPUT" ]; then
    echo "Done. The file is on your Desktop:"
    echo "  Messages $SAFE.txt"
    echo
    echo "Opening the folder for you."
    open -R "$OUTPUT" 2>/dev/null
else
    echo "No conversation matched what you entered."
    echo "Check the list above, then double-click Export Messages and paste the exact one."
fi

echo
echo "Press Return to close this window."
read -r _
