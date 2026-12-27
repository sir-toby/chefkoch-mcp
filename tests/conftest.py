from collections.abc import Iterator

import pytest
import respx

from chefkoch_mcp import server
from chefkoch_mcp.client import ChefkochClient

from .test_client import mock_login


@pytest.fixture
def router(monkeypatch: pytest.MonkeyPatch) -> Iterator[respx.Router]:
    monkeypatch.setattr(server, "_client", ChefkochClient("a@b.de", "pw"))
    with respx.mock(assert_all_called=False) as r:
        mock_login(r, ["tok"])
        yield r
