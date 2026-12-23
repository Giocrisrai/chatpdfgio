"""Sign-in against Firebase Authentication (email and password)."""

import logging
import os
from typing import Optional

import requests

logger = logging.getLogger(__name__)

SIGN_IN_URL = "https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword"


class AuthUnavailable(RuntimeError):
    """Sign-in could not be attempted: missing configuration or no connection."""


def auth_disabled() -> bool:
    """Sign-in is skipped only when AUTH_DISABLED=true is set on purpose (local use)."""
    return os.environ.get("AUTH_DISABLED", "").strip().lower() == "true"


def sign_in(email: str, password: str, timeout: float = 15.0) -> Optional[str]:
    """Return the verified email, or ``None`` when the credentials are rejected.

    Raises ``AuthUnavailable`` when they could not be checked, so a failure is
    never mistaken for a successful sign-in.
    """
    api_key = os.environ.get("FIREBASE_API_KEY")
    if not api_key:
        raise AuthUnavailable("FIREBASE_API_KEY is not set")
    if not email or not password:
        return None
    try:
        response = requests.post(
            SIGN_IN_URL,
            params={"key": api_key},
            json={"email": email, "password": password, "returnSecureToken": True},
            timeout=timeout,
        )
    except requests.RequestException as error:
        # The exception text carries the URL, and with it the key: log only its type.
        raise AuthUnavailable(type(error).__name__) from None
    if response.status_code == 400:
        return None
    if response.status_code != 200:
        raise AuthUnavailable(f"HTTP {response.status_code}")
    body = response.json()
    return body.get("email") if body.get("idToken") else None
