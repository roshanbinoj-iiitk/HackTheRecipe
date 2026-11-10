"""The backend must start from any directory and fail loudly without its CSV.

Each case runs in a subprocess because storage loads the catalogue at import
time, and the working directory is exactly what is under test.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

SERVER_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SERVER_DIR.parent

_PROBE = f"""
import json, sys
sys.path.insert(0, {str(SERVER_DIR)!r})
from fastapi.testclient import TestClient
import main
client = TestClient(main.app)
body = client.get("/api/products", params={{"page_size": 1}}).json()
print(json.dumps({{
    "total": body["total"],
    "first": body["items"][0]["productName"],
    "favicon": client.get("/favicon.ico").status_code,
}}))
"""

_MISSING_CSV = f"""
import builtins, pathlib, sys
sys.path.insert(0, {str(SERVER_DIR)!r})
_real_open = builtins.open
def fake_open(path, *args, **kwargs):
    if pathlib.Path(str(path)).name == "bigbasket_products.csv":
        raise FileNotFoundError(2, "No such file or directory", str(path))
    return _real_open(path, *args, **kwargs)
builtins.open = fake_open
import main
"""


def _run(code: str, cwd: Path, db_dir: Path) -> subprocess.CompletedProcess:
    env = dict(os.environ, DB_DIR=str(db_dir), REDIS_URL="", GEMINI_API_KEY="test-not-used")
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
    )


def _probe(cwd: Path, db_dir: Path) -> dict:
    result = _run(_PROBE, cwd, db_dir)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout.strip().splitlines()[-1])


def test_starts_from_repo_root(tmp_path):
    body = _probe(REPO_ROOT, tmp_path)
    assert body["total"] > 27000
    assert body["first"].strip() != ""
    assert body["favicon"] == 200


def test_starts_from_server_dir(tmp_path):
    body = _probe(SERVER_DIR, tmp_path)
    assert body["total"] > 27000
    assert body["favicon"] == 200


def test_missing_csv_stops_startup(tmp_path):
    result = _run(_MISSING_CSV, REPO_ROOT, tmp_path)
    assert result.returncode != 0
    assert "FileNotFoundError" in result.stderr
