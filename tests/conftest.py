"""Tests must not depend on the developer's local .env (provider, key, model)."""

import os
import tempfile

os.environ["TUTOR_PROVIDER"] = "mock"
os.environ["APP_ENV"] = "test"
os.environ.pop("GEMINI_API_KEY", None)
# Demo accounts go to a throwaway file, never the developer's real database.
os.environ["SLJ_DB_PATH"] = os.path.join(tempfile.mkdtemp(prefix="slj-test-"), "demo.sqlite3")
