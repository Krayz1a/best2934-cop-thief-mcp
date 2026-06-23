"""Automated delivery of the JSON report to the instructor (assignment §9).

The cop agent must e-mail the structured report at the end of the series. The
spec recommends the Gmail API with **token-based** OAuth (a one-time-use,
multi-use short-lived token tied to its scope) rather than a stored password,
because a password committed to a repo is exposed at clone time while a revoked
OAuth token is worthless to an attacker.

Delivery strategy (``reporting.method`` in config):
  * ``gmail`` / ``auto`` — use the Gmail API if ``google-api-python-client`` and
    OAuth ``credentials.json``/``token.json`` are present.
  * SMTP fallback — if Gmail libs/creds are absent but ``$SMTP_USERNAME`` /
    ``$SMTP_PASSWORD`` are set (stdlib ``smtplib`` — works with a Gmail
    *app password*). Still token-like: an app password is independently
    revocable.
  * file fallback — otherwise write the report next to the run output and print
    instructions, so the pipeline always completes.

The e-mail body is the JSON report and nothing else (§9: "body contains only
the structured JSON").
"""
from __future__ import annotations

import base64
import json
import os
import smtplib
from email.mime.text import MIMEText
from typing import Any

GMAIL_SCOPE = ["https://www.googleapis.com/auth/gmail.send"]


def _subject(report: dict[str, Any]) -> str:
    return f"[cop-thief] {report.get('report_type', 'game')} report — {report.get('group_name', '')}"


def send_report(report: dict[str, Any], cfg: dict[str, Any]) -> tuple[str, str]:
    """Return ``(method_used, detail)``."""
    rcfg = cfg.get("reporting", {})
    recipient = cfg.get("report_recipient", "")
    body = json.dumps(report, indent=2)  # body is ONLY the JSON
    subject = _subject(report)
    method = rcfg.get("method", "auto")

    if not rcfg.get("send_email", False):
        return "disabled", "reporting.send_email is false; report saved to file only"

    if method in ("gmail", "auto"):
        ok, detail = _try_gmail(cfg, recipient, subject, body)
        if ok:
            return "gmail", detail
        if method == "gmail":
            return "gmail-failed", detail

    ok, detail = _try_smtp(cfg, recipient, subject, body)
    if ok:
        return "smtp", detail
    return "not-sent", detail


def _try_gmail(cfg, recipient, subject, body) -> tuple[bool, str]:
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
    except ImportError:
        return False, "google api libraries not installed"

    rcfg = cfg.get("reporting", {})
    creds_path = rcfg.get("gmail_credentials", "credentials.json")
    token_path = rcfg.get("gmail_token", "token.json")
    creds = None
    try:
        if os.path.exists(token_path):
            creds = Credentials.from_authorized_user_file(token_path, GMAIL_SCOPE)
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                if not os.path.exists(creds_path):
                    return False, f"missing OAuth client file {creds_path}"
                flow = InstalledAppFlow.from_client_secrets_file(creds_path, GMAIL_SCOPE)
                creds = flow.run_local_server(port=0)
            with open(token_path, "w", encoding="utf-8") as fh:
                fh.write(creds.to_json())

        service = build("gmail", "v1", credentials=creds)
        msg = MIMEText(body, "plain", "utf-8")
        msg["to"] = recipient
        msg["subject"] = subject
        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
        sent = service.users().messages().send(userId="me", body={"raw": raw}).execute()
        return True, f"gmail message id {sent.get('id')}"
    except Exception as exc:  # noqa: BLE001
        return False, f"gmail send failed: {exc}"


def _try_smtp(cfg, recipient, subject, body) -> tuple[bool, str]:
    rcfg = cfg.get("reporting", {})
    smtp = rcfg.get("smtp", {})
    user = os.environ.get(smtp.get("username_env", "SMTP_USERNAME"))
    pwd = os.environ.get(smtp.get("password_env", "SMTP_PASSWORD"))
    if not (user and pwd):
        return False, "SMTP credentials not set in environment"
    try:
        msg = MIMEText(body, "plain", "utf-8")
        msg["From"] = user
        msg["To"] = recipient
        msg["Subject"] = subject
        with smtplib.SMTP(smtp.get("host", "smtp.gmail.com"), smtp.get("port", 587)) as server:
            server.starttls()
            server.login(user, pwd)
            server.sendmail(user, [recipient], msg.as_string())
        return True, f"sent via SMTP to {recipient}"
    except Exception as exc:  # noqa: BLE001
        return False, f"smtp send failed: {exc}"
