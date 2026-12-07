import os
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


@pytest.fixture()
def db(tmp_path):
    from core import config, db as dbm
    path = str(tmp_path / "t.db")
    config.DB_PATH = path
    dbm.reset_db(path)
    return path
