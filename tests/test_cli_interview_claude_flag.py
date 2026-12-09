from exec_org import interview as iv
from exec_org.cli import main


def test_interview_claude_flag_passes_the_roster_through_the_polisher(tmp_path, monkeypatch, capsys):
    company = tmp_path / "company.md"
    company.write_text("We run a small online store selling coffee beans.", encoding="utf-8")
    seen = {}

    def fake_polish(seats, text, **kwargs):
        seen["count"] = len(seats)
        seen["text"] = text
        return seats[:1]

    monkeypatch.setattr(iv, "polish_with_claude", fake_polish)
    rc = main(["interview", "--from", str(company), "--claude"])
    out = capsys.readouterr().out
    assert rc == 0
    assert seen["count"] > 1
    assert "coffee beans" in seen["text"]
    # the polished (trimmed) roster is what gets rendered and counted
    assert "# 1 seats for a" in out


def test_interview_without_claude_flag_never_calls_the_polisher(tmp_path, monkeypatch, capsys):
    company = tmp_path / "company.md"
    company.write_text("We run a small online store selling coffee beans.", encoding="utf-8")

    def boom(*a, **k):
        raise AssertionError("polisher must not run without --claude")

    monkeypatch.setattr(iv, "polish_with_claude", boom)
    assert main(["interview", "--from", str(company)]) == 0
    capsys.readouterr()
