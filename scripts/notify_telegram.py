from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import urllib.error
import urllib.parse
import urllib.request


MAX_MESSAGE_LENGTH = 3500


def _chunk_message(message: str, size: int = MAX_MESSAGE_LENGTH) -> list[str]:
    if len(message) <= size:
        return [message]
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0
    for line in message.splitlines():
        projected = current_len + len(line) + 1
        if projected > size and current:
            chunks.append("\n".join(current))
            current = [line]
            current_len = len(line) + 1
        else:
            current.append(line)
            current_len = projected
    if current:
        chunks.append("\n".join(current))
    return chunks


def send_summary(message: str, token: str | None = None, chat_id: str | None = None, timeout: int = 20) -> dict:
    token = token or os.getenv("TELEGRAM_BOT_TOKEN", "")
    chat_id = chat_id or os.getenv("TELEGRAM_CHAT_ID", "")
    if not token or not chat_id:
        return {"ok": False, "status": "skipped", "detail": "Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID"}

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        for chunk in _chunk_message(message):
            payload = urllib.parse.urlencode({"chat_id": chat_id, "text": chunk}).encode("utf-8")
            request = urllib.request.Request(url, data=payload, method="POST")
            with urllib.request.urlopen(request, timeout=timeout) as response:
                parsed = json.loads(response.read().decode("utf-8"))
                if not parsed.get("ok"):
                    return {"ok": False, "status": "failed", "detail": json.dumps(parsed)}
    except urllib.error.URLError as exc:
        return {"ok": False, "status": "failed", "detail": str(exc)}
    return {"ok": True, "status": "sent", "detail": "Message delivered"}


def main() -> int:
    parser = argparse.ArgumentParser(description="Send a Telegram message using Repo-Chief settings.")
    parser.add_argument("--message", help="Message text to send.")
    parser.add_argument("--test", action="store_true", help="Send a Repo-Chief Telegram test message.")
    parser.add_argument("--summary-file", help="Path to a markdown summary file to send.")
    args = parser.parse_args()
    message = args.message
    if args.test:
        message = "Repo-Chief Telegram integration is working."
    elif args.summary_file:
        message = Path(args.summary_file).read_text(encoding="utf-8")
    if not message:
        parser.error("provide --message, --test, or --summary-file")
    result = send_summary(message)
    print(result["status"])
    if result.get("detail"):
        print(result["detail"])
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
