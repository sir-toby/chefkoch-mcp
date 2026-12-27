from collections.abc import Iterator

import pytest
import respx
from fastmcp import Client
from fastmcp.client.client import CallToolResult
from fastmcp.exceptions import ToolError

from chefkoch_mcp import server
from chefkoch_mcp.client import API, ChefkochClient

from .test_client import UID, mock_login
from .test_recipe import PRIVATE, PUBLIC

LINK = "https://www.chefkoch.de/rezepte/123/Hefezopf.html"


@pytest.fixture
def router(monkeypatch: pytest.MonkeyPatch) -> Iterator[respx.Router]:
    monkeypatch.setattr(server, "_client", ChefkochClient("a@b.de", "pw"))
    with respx.mock(assert_all_called=False) as r:
        mock_login(r, ["tok"])
        yield r


async def get_recipe(recipe_id: str, **args: float) -> CallToolResult:
    async with Client(server.build()) as c:
        return await c.call_tool("get_recipe", {"recipe_id": recipe_id} | args)


@pytest.mark.parametrize(
    "id_or_link",
    [
        "123",
        LINK,
        f" {LINK} ",
        f"{LINK}?utm_source=app&portionen=4",
        f"{LINK}#zubereitung",
        "https://www.chefkoch.de/rezepte/123",
        "https://www.chefkoch.de/rezepte/123/",
        "https://www.chefkoch.de/rezepte/123?x=1",
        "http://chefkoch.de/rezepte/123/Hefezopf.html",
        "www.chefkoch.de/rezepte/123/Hefezopf.html",
    ],
)
async def test_reads_public_recipe_by_id_or_link(router, id_or_link):
    route = router.get(f"{API}/recipes/123").respond(200, json=PUBLIC)

    result = await get_recipe(id_or_link)

    assert route.call_count == 1
    assert result.structured_content["title"] == "Hefezopf"


@pytest.mark.parametrize(
    "link",
    [
        "https://example.com/rezepte/123/Hefezopf.html",
        "https://www.chefkoch.de.example.com/rezepte/123/x.html",
        "https://www.chefkoch.de@example.com/rezepte/123/x.html",
        "https://example.com/?u=https://www.chefkoch.de/rezepte/123/x.html",
        "https://www.chefkoch.de/magazin/artikel/123/x.html",
        "https://www.chefkoch.de/rezepte/was-koche-ich-heute/",
        "https://www.chefkoch.de/",
        "ftp://www.chefkoch.de/rezepte/123/x.html",
        "https://[kaputt/rezepte/123",
        "example.com",
        "../cookbooks/1",
    ],
)
async def test_other_links_are_refused_without_any_request(router, link):
    with pytest.raises(ToolError, match="kein Link auf ein öffentliches Chefkoch-Rezept"):
        await get_recipe(link)
    assert not router.calls


async def test_plus_recipe_is_read_with_the_account(router):
    route = router.get(f"{API}/recipes/123").respond(200, json=PUBLIC | {"isPlus": True})

    result = await get_recipe(LINK)

    assert route.calls.last.request.headers["X-Chefkoch-Api-Token"] == "tok"
    assert "- 1 kg Mehl, Type 405" in result.content[0].text


async def test_link_is_scaled_to_servings(router):
    router.get(f"{API}/recipes/123").respond(200, json=PUBLIC)

    assert "- 3 kg Mehl" in (await get_recipe(LINK, servings=3)).content[0].text


async def test_private_recipe_is_still_read_by_id(router):
    route = router.get(f"{API}/cookbooks/user-{UID}/private-recipes/{PRIVATE['id']}").respond(200, json=PRIVATE)

    result = await get_recipe(PRIVATE["id"], servings=4)

    assert route.called
    assert "- 300 g Linsen" in result.content[0].text
