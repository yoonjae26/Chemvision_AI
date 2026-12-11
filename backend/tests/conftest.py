import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent))  # repo root: presentation_service / ai packages
TEST_DB = ROOT / f"test_chemvision_{os.getpid()}.db"  # per-run file: a stale lock can never block a run
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["AI_PROVIDER"] = "offline"  # tests never call external LLMs
os.environ["AI_RATE_LIMIT_PER_MINUTE"] = "1000"
os.environ["PRESENTATION_JOBS_INLINE"] = "true"   # run PPTX jobs synchronously in tests
os.environ["PRESENTATION_PREVIEWS"] = "false"     # LibreOffice previews are tested separately
os.environ["STORAGE_DIR"] = str(ROOT / f"test_storage_{os.getpid()}")
os.environ["LOCAL_LLM_BASE_URL"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture(scope="session")
def client():
    from app.core.database import engine as _engine
    _engine.dispose()  # earlier unit tests may have opened pooled connections (e.g. RAG lookups)
    if TEST_DB.exists():
        TEST_DB.unlink()
    from app.main import app
    with TestClient(app) as c:
        yield c
    from app.core.database import engine
    engine.dispose()
    TEST_DB.unlink(missing_ok=True)
    import shutil
    shutil.rmtree(ROOT / f"test_storage_{os.getpid()}", ignore_errors=True)


_counter = {"n": 0}


@pytest.fixture
def make_user(client):
    def _make(role="student", **kw):
        _counter["n"] += 1
        body = {"email": f"{role}{_counter['n']}@example.com", "password": "password123",
                "display_name": f"{role} {_counter['n']}", "role": role, **kw}
        r = client.post("/api/v1/auth/register", json=body)
        assert r.status_code == 201, r.text
        data = r.json()
        return {"headers": {"Authorization": f"Bearer {data['access_token']}"}, **data}
    return _make
