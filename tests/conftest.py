from pathlib import Path
from unittest.mock import Mock

import pytest
import requests


@pytest.fixture(autouse=True)
def no_live_requests(monkeypatch):
    def reject(*args, **kwargs):
        pytest.fail("Unexpected outbound request")

    monkeypatch.setattr(requests.Session, "request", reject)


@pytest.fixture
def soap_response():
    return (Path(__file__).parent / "fixtures" / "status-response.xml").read_bytes()


@pytest.fixture
def mock_post(monkeypatch):
    def install(content=b"", *, code=200, exception=None):
        response = requests.Response()
        response.status_code = code
        response._content = content
        post = Mock(return_value=response, side_effect=exception)
        monkeypatch.setattr(requests, "post", post)
        return post

    return install
