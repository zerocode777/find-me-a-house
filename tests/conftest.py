import pytest
from sqlalchemy.orm import sessionmaker

from shared.db import init_db


@pytest.fixture
def db_session():
    engine = init_db("sqlite:///:memory:")
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
