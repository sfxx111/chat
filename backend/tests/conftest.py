import os
from pathlib import Path
from tempfile import gettempdir


TEST_DATABASE = Path(gettempdir()) / "ai_demo_pytest.db"
if TEST_DATABASE.exists():
    TEST_DATABASE.unlink()
os.environ["DATABASE_PATH"] = str(TEST_DATABASE)
