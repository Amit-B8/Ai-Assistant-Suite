"""No unit test may make a real HTTP request."""
from unittest.mock import Mock
import pytest
import requests


@pytest.fixture(autouse=True)
def block_network(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("Network access is forbidden in the offline suite.")
    monkeypatch.setattr(requests.sessions.Session, "request", blocked)


@pytest.fixture
def http(monkeypatch):
    response = Mock()
    response.__enter__ = Mock(return_value=response)
    response.__exit__ = Mock(return_value=False)
    post = Mock(return_value=response)
    monkeypatch.setattr("src.services.llm_service.requests.post", post)
    return post, response
