"""Sign-in and rendering, without Firebase and without the API."""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import requests
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import api_client, authentication  # noqa: E402


def reply(status, body=None):
    return SimpleNamespace(
        status_code=status, json=lambda: body or {}, raise_for_status=lambda: None
    )


@pytest.fixture(autouse=True)
def environment(monkeypatch):
    for name in ("AUTH_DISABLED", "API_KEY", "LOGO_URL"):
        monkeypatch.setenv(name, "")
    monkeypatch.setenv("FIREBASE_API_KEY", "test-key")


def run():
    return AppTest.from_file(str(ROOT / "main.py"), default_timeout=20).run()


def submit(app, email="ana@example.com", password="secret"):
    app.text_input[0].input(email)
    app.text_input[1].input(password)
    return app.button[0].click().run()


def test_a_wrong_password_does_not_sign_in(monkeypatch):
    # Regression: any password was accepted, because the error text was truthy.
    monkeypatch.setattr(authentication.requests, "post", lambda *a, **k: reply(400))
    app = submit(run())
    assert not app.exception and app.session_state.user is None
    assert "incorrectos" in app.error[0].value and len(app.chat_input) == 0


def test_a_right_password_signs_in(monkeypatch):
    ok = reply(200, {"idToken": "t", "email": "ana@example.com"})
    monkeypatch.setattr(authentication.requests, "post", lambda *a, **k: ok)
    app = submit(run())
    assert not app.exception and app.session_state.user == "ana@example.com"
    assert len(app.chat_input) == 1


@pytest.mark.parametrize("failure", ["no key", "offline", "server error"])
def test_sign_in_fails_closed(monkeypatch, failure):
    def post(*args, **kwargs):
        if failure == "offline":
            raise requests.ConnectionError("https://example/?key=test-key")
        return reply(503)

    monkeypatch.setattr(authentication.requests, "post", post)
    if failure == "no key":
        monkeypatch.setenv("FIREBASE_API_KEY", "")
    with pytest.raises(authentication.AuthUnavailable) as error:
        authentication.sign_in("ana@example.com", "secret")
    assert "test-key" not in str(error.value)
    app = submit(run())
    assert app.session_state.user is None and len(app.chat_input) == 0


def test_answers_cannot_load_images_or_hide_links(monkeypatch):
    monkeypatch.setenv("AUTH_DISABLED", "true")
    body = {"response": "**ok** ![x](https://evil.example/?d=1)", "sources": []}
    monkeypatch.setattr(api_client.requests, "post", lambda *a, **k: reply(200, body))
    app = run().chat_input[0].set_value("hola").run()
    texts = [item.value for item in app.markdown]
    assert not app.exception and any("**ok**" in text for text in texts)
    assert not any("![" in text or "](" in text and "[" in text for text in texts)


def test_the_question_travels_in_the_body_with_the_api_key(monkeypatch):
    seen = {}
    monkeypatch.setenv("API_KEY", "k")
    monkeypatch.setattr(
        api_client.requests, "post", lambda url, **k: seen.update(url=url, **k) or reply(200)
    )
    api_client.ask("private question", "http://api")
    assert "private" not in seen["url"] and seen["json"] == {"query": "private question"}
    assert seen["headers"] == {"X-API-Key": "k"}
