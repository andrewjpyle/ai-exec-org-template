"""GitHub reader: token header, and the honest-unavailable paths."""

from datetime import datetime, timezone

from conftest import FakeHTTP

from exec_org.readers import github

NOW = datetime(2026, 9, 28, tzinfo=timezone.utc)


def test_token_becomes_bearer_header_and_absent_token_sends_none(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_abc")
    h = github._headers()
    assert h["Authorization"] == "Bearer ghp_abc"
    assert h["Accept"] == "application/vnd.github+json"
    monkeypatch.delenv("GITHUB_TOKEN")
    assert "Authorization" not in github._headers()


def test_change_failure_rate_is_unavailable_when_nothing_finished(monkeypatch):
    deployments = [
        {"created_at": "2026-09-20T00:00:00Z", "statuses_url": "https://api.github.com/s/1"},
        {"created_at": "2026-09-21T00:00:00Z", "statuses_url": "https://api.github.com/s/2"},
        {"created_at": "2026-07-01T00:00:00Z", "statuses_url": "https://api.github.com/s/3"},  # old
    ]
    fake = FakeHTTP({"/deployments": deployments, "/s/1": [{"state": "queued"}], "/s/2": [],
                     "/s/3": [{"state": "failure"}]})
    monkeypatch.setattr(github, "get_json", fake)
    out = github.change_failure_rate("acme/web", environment="staging", days=14, now=NOW)()
    assert out == {"unavailable": "no finished staging deployments in 14d"}
    assert fake.calls[0][1] == {"environment": "staging", "per_page": 100}


def test_ci_pass_rate_is_unavailable_without_success_or_failure_runs(monkeypatch):
    runs = {"workflow_runs": [{"conclusion": "cancelled"}, {"conclusion": None}]}
    fake = FakeHTTP({"/actions/runs": runs})
    monkeypatch.setattr(github, "get_json", fake)
    out = github.ci_pass_rate("acme/web", branch="dev", days=3, now=NOW)()
    assert out == {"unavailable": "no completed runs on dev in 3d"}
    assert fake.calls[0][1]["created"] == ">=2026-09-25"
    assert fake.calls[0][1]["branch"] == "dev"
    monkeypatch.setattr(github, "get_json", FakeHTTP({"/actions/runs": {}}))
    assert "unavailable" in github.ci_pass_rate("acme/web", now=NOW)()
