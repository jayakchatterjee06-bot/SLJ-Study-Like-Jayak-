"""Tests must not depend on the developer's local .env (provider, key, model)."""

import os

os.environ["TUTOR_PROVIDER"] = "mock"
os.environ["APP_ENV"] = "test"
os.environ.pop("GEMINI_API_KEY", None)
