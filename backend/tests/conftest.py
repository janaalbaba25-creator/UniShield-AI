import pytest

from app.security import abuse


@pytest.fixture(autouse=True)
def reset_process_local_abuse_state():
    abuse.reset_state()
    yield
    abuse.reset_state()
