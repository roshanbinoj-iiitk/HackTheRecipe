"""Shared pytest setup.

Tests must never reach Gemini or a real Redis. The environment below is set
before any app module is imported; load_dotenv() does not override variables
that already exist, so a developer's fastapi_server/.env is ignored here.
"""
import os
import sys
import tempfile
from pathlib import Path

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

os.environ["DB_DIR"] = tempfile.mkdtemp(prefix="htr-test-db-")
os.environ["REDIS_URL"] = ""
os.environ["REDIS_PASSWORD"] = ""
os.environ["GEMINI_API_KEY"] = "test-not-used"
