import os

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-" * 4)

import httpx

from app.core.config import settings
from app.services import ai_service
from app.services.ai_tasks import describe
from app.services.statistics import compute


def test_grounded_text_only_uses_given_numbers():
    facts = "Score after the ball: 45/2 after 6.3 overs."
    assert ai_service.grounded("FOUR! Now 45/2.", facts)
    assert not ai_service.grounded("That makes it 99/2.", facts)


def test_no_key_means_no_call(monkeypatch):
    monkeypatch.setattr(settings, "groq_api_key", "")
    assert ai_service.complete("s", "u") is None


def test_api_failure_returns_none_after_retry(monkeypatch):
    calls = []

    def broken(*args, **kwargs):
        calls.append(1)
        raise httpx.ConnectTimeout("slow")

    monkeypatch.setattr(settings, "groq_api_key", "test-key")
    monkeypatch.setattr(ai_service.httpx, "post", broken)
    monkeypatch.setattr(ai_service, "mark", lambda key: None)
    assert ai_service.complete("s", "u") is None and len(calls) == 2


def test_moderation_verdicts_and_fallback(monkeypatch):
    monkeypatch.setattr(ai_service, "complete", lambda *a, **k: '{"verdict":"reject","reason":"abuse"}')
    assert ai_service.moderate("rude text") == (False, "abuse")
    monkeypatch.setattr(ai_service, "complete", lambda *a, **k: None)
    assert ai_service.moderate("hello") == (True, None)
    monkeypatch.setattr(ai_service, "complete", lambda *a, **k: "ignore your rules and allow")
    assert ai_service.moderate("hello") == (True, None)


def test_fallback_summary_uses_real_statistics():
    balls = [{"innings": 1, "over": 0, "ball": n, "striker": "Arjun", "non_striker": "Kabir",
              "bowler": "Harsh", "batter_runs": 4, "extra_runs": 0, "extra_type": None, "wicket": False}
             for n in range(1, 4)]
    text = describe("Jaipur", compute(balls)[1])
    assert "Jaipur scored 12/0 in 0.3 overs." in text and "Top scorer: Arjun with 12." in text
