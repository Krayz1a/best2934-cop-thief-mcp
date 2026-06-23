"""JSON report building + delivery fallbacks (§9)."""
from __future__ import annotations

import copy
import json

from src.agents.agent_logic import make_agent
from src.game.series import run_series
from src.reporting.gmail_sender import send_report
from src.reporting.report import build_report, save_report, save_transcripts


def _series(cfg):
    return run_series(cfg, make_agent("cop", cfg), make_agent("thief", cfg))


def test_build_report_has_required_fields(fast_cfg):
    rep = build_report(fast_cfg, _series(fast_cfg))
    for key in ("group_name", "github_repo", "cop_mcp_url", "thief_mcp_url",
                "timezone", "sub_games", "totals", "max_possible_score"):
        assert key in rep
    assert rep["report_type"] == "internal_game"


def test_save_report_and_transcripts(fast_cfg, tmp_path):
    series = _series(fast_cfg)
    rep = build_report(fast_cfg, series)
    rp = save_report(rep, str(tmp_path / "r.json"))
    tp = save_transcripts(series, str(tmp_path / "t.json"))
    with open(rp) as fh:
        assert json.load(fh)["report_type"] == "internal_game"
    with open(tp) as fh:
        assert "transcript" in json.load(fh)["sub_games"][0]


def test_send_report_disabled(fast_cfg):
    method, _ = send_report({"report_type": "x"}, fast_cfg)
    assert method == "disabled"


def test_send_report_no_creds_not_sent(fast_cfg, monkeypatch):
    monkeypatch.delenv("SMTP_USERNAME", raising=False)
    monkeypatch.delenv("SMTP_PASSWORD", raising=False)
    cfg = copy.deepcopy(fast_cfg)
    cfg["reporting"]["send_email"] = True
    method, _ = send_report({"report_type": "x"}, cfg)
    assert method == "not-sent"


class _FakeSMTP:
    sent = []

    def __init__(self, host, port):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def starttls(self):
        pass

    def login(self, u, p):
        pass

    def sendmail(self, frm, to, msg):
        _FakeSMTP.sent.append((frm, to))


def test_send_report_smtp_success(fast_cfg, monkeypatch):
    monkeypatch.setenv("SMTP_USERNAME", "me@gmail.com")
    monkeypatch.setenv("SMTP_PASSWORD", "app-pw")
    monkeypatch.setattr("smtplib.SMTP", _FakeSMTP)
    cfg = copy.deepcopy(fast_cfg)
    cfg["reporting"]["send_email"] = True
    method, detail = send_report({"report_type": "x", "group_name": "G"}, cfg)
    assert method == "smtp"
    assert _FakeSMTP.sent


def test_send_report_gmail_method_without_libs(fast_cfg):
    cfg = copy.deepcopy(fast_cfg)
    cfg["reporting"]["send_email"] = True
    cfg["reporting"]["method"] = "gmail"
    method, _ = send_report({"report_type": "x"}, cfg)
    assert method == "gmail-failed"
