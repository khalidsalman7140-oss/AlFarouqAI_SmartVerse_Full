import os
import pytest
from sqlalchemy import text
from app.db import connect, Base

@pytest.fixture(autouse=True)
def isolated_database():
    url=os.getenv('SV_TEST_DATABASE_URL')
    if url:
        e,_=connect(url)
        if not e.url.database or not e.url.database.endswith('_test'):
            raise RuntimeError('Use an isolated disposable database ending in _test')
        Base.metadata.drop_all(e)
    yield
    if url: Base.metadata.drop_all(e); e.dispose()
