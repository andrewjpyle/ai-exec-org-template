"""Gaps in the Stripe reader: key guards, filters, labels and the paging stops."""

from datetime import datetime, timedelta, timezone

import pytest
from conftest import FakeHTTP

from exec_org.readers import stripe

NOW = datetime(2026, 9, 28, tzinfo=timezone.utc)


def _route(pages, seen_params):
    """Serve `pages` in order and keep a copy of the params each call sent."""
    it = iter(pages)

    def _page(params):
        seen_params.append(dict(params))
        return next(it)

    return FakeHTTP({"balance_transactions": _page})


def test_missing_key_is_unavailable_and_makes_no_call(monkeypatch):
    fake = FakeHTTP({})
    monkeypatch.setattr(stripe, "get_json", fake)
    assert stripe.revenue_per_day(now=NOW)() == {"unavailable": "STRIPE_API_KEY not set"}
    monkeypatch.setenv("STRIPE_API_KEY", "")
    assert stripe.revenue_per_day(now=NOW)() == {"unavailable": "STRIPE_API_KEY not set"}
    assert fake.calls == []


@pytest.mark.parametrize("key", ["sk_live_abc", "sk_test_abc"])
def test_secret_keys_are_refused_before_any_call(monkeypatch, key):
    fake = FakeHTTP({})
    monkeypatch.setattr(stripe, "get_json", fake)
    monkeypatch.setenv("STRIPE_API_KEY", key)
    out = stripe.revenue_per_day(now=NOW)()
    assert out == {"unavailable": "use a restricted read-only key (rk_...), not a secret key"}
    assert fake.calls == []


def test_request_shape_window_and_auth(monkeypatch):
    monkeypatch.setenv("STRIPE_API_KEY", "rk_test_abc")
    seen = []
    fake = _route([{"data": [], "has_more": False}], seen)
    monkeypatch.setattr(stripe, "get_json", fake)
    stripe.revenue_per_day(days=3, now=NOW)()
    assert len(fake.calls) == 1
    url, _, headers = fake.calls[0]
    assert url == "https://api.stripe.com/v1/balance_transactions"
    assert headers == {"Authorization": "Bearer rk_test_abc"}
    assert seen[0] == {"created[gte]": int((NOW - timedelta(days=3)).timestamp()), "limit": 100}


def test_totals_filter_currency_and_ignore_other_types(monkeypatch):
    monkeypatch.setenv("STRIPE_API_KEY", "rk_live_abc")
    page = {"data": [
        {"id": "1", "type": "charge", "amount": 10000, "currency": "eur"},
        {"id": "2", "type": "payment", "amount": 4000, "currency": "eur"},
        {"id": "3", "type": "payment_refund", "amount": -1000, "currency": "eur"},
        {"id": "4", "type": "refund", "amount": -2000, "currency": "eur"},
        {"id": "5", "type": "payout", "amount": -50000, "currency": "eur"},
        {"id": "6", "type": "stripe_fee", "amount": -300, "currency": "eur"},
        {"id": "7", "type": "charge", "amount": 77777, "currency": "usd"},
        {"id": "8", "type": "charge", "currency": "eur"},
    ], "has_more": False}
    monkeypatch.setattr(stripe, "get_json", _route([page], []))
    out = stripe.revenue_per_day(days=2, currency="eur", key="cro_revenue", now=NOW)()
    # 10000 + 4000 - 1000 - 2000 + 0 = 11000 cents over 2 days; payout and fee add nothing.
    assert out == {"cro_revenue": 55.0, "transactions": 7, "currency": "eur"}


def test_no_transactions_is_a_real_zero(monkeypatch):
    monkeypatch.setenv("STRIPE_API_KEY", "rk_live_abc")
    monkeypatch.setattr(stripe, "get_json", _route([{"data": [], "has_more": False}], []))
    assert stripe.revenue_per_day(now=NOW)() == {"revenue_per_day": 0.0, "transactions": 0, "currency": "usd"}


def test_rounds_to_cents(monkeypatch):
    monkeypatch.setenv("STRIPE_API_KEY", "rk_live_abc")
    page = {"data": [{"id": "a", "type": "charge", "amount": 1000, "currency": "usd"}], "has_more": False}
    monkeypatch.setattr(stripe, "get_json", _route([page], []))
    assert stripe.revenue_per_day(days=3, now=NOW)()["revenue_per_day"] == 3.33


def test_empty_page_stops_paging_even_if_has_more(monkeypatch):
    monkeypatch.setenv("STRIPE_API_KEY", "rk_live_abc")
    fake = _route([{"data": [], "has_more": True}], [])
    monkeypatch.setattr(stripe, "get_json", fake)
    out = stripe.revenue_per_day(now=NOW)()
    assert len(fake.calls) == 1
    assert out["transactions"] == 0


def test_paging_cursor_and_cap(monkeypatch):
    monkeypatch.setenv("STRIPE_API_KEY", "rk_live_abc")
    seen = []
    calls = {"n": 0}

    def _endless(params):
        seen.append(dict(params))
        calls["n"] += 1
        n = calls["n"]
        return {"data": [{"id": f"tx{n}", "type": "charge", "amount": 700, "currency": "usd"}],
                "has_more": True}

    fake = FakeHTTP({"balance_transactions": _endless})
    monkeypatch.setattr(stripe, "get_json", fake)
    out = stripe.revenue_per_day(days=7, now=NOW)()
    assert len(fake.calls) == stripe.MAX_PAGES == 50
    assert "starting_after" not in seen[0]
    assert seen[1]["starting_after"] == "tx1"
    assert seen[-1]["starting_after"] == "tx49"
    assert out == {"revenue_per_day": 50.0, "transactions": 50, "currency": "usd"}
