#!/usr/bin/env python3
"""One-off Gmail API connection / authorization helper (assignment §9).

Prerequisites (do these once in the Google Cloud Console — see README §9):
  1. Create a project and **enable the Gmail API**.
  2. Configure the OAuth consent screen (User type: External) and add your
     Google account as a **Test user**.
  3. Create an **OAuth client ID** of type **Desktop app** and download the JSON
     as ``credentials.json`` into the project root.
  4. Install the cloud extra:  ``uv sync --extra cloud``

Then run this script:  ``uv run python scripts/connect_gmail.py``
It opens a browser for consent, writes ``token.json`` (the revocable OAuth
token), and sends a small connectivity-test e-mail to the configured recipient.
After this, ``uv run python run_local.py --send-email`` will deliver real reports.
"""
from __future__ import annotations

import sys

from src.config import load_config
from src.reporting.gmail_sender import send_report


def main() -> int:
    cfg = load_config()
    cfg.setdefault("reporting", {})
    cfg["reporting"]["send_email"] = True
    cfg["reporting"]["method"] = "gmail"  # force the Gmail API path

    report = {
        "report_type": "connectivity_test",
        "group_name": cfg.get("group_name", ""),
        "note": "Gmail API connectivity test — if you received this, auth works.",
    }
    method, detail = send_report(report, cfg)
    print(f"delivery: {method} — {detail}")
    print(f"recipient: {cfg.get('report_recipient')}")
    if method != "gmail":
        print("\nNot sent via Gmail. Common causes:")
        print("  - run `uv sync --extra cloud` (google libraries missing)")
        print("  - place your OAuth `credentials.json` in the project root")
        print("  - complete the browser consent when prompted")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
