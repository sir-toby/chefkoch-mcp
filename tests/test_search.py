import pytest
import respx
from fastmcp import Client
from fastmcp.client.client import CallToolResult
from fastmcp.exceptions import ToolError

from chefkoch_mcp import server
from chefkoch_mcp.client import API
from chefkoch_mcp.search import Hit, SearchResult

from .tools import call, structured, text


def item(recipe_id: str = "1", **overrides: object) -> dict[str, object]:
    recipe = {
        "id": recipe_id,
        "title": "Spinatlasagne",
        "siteUrl": f"https://www.chefkoch.de/rezepte/{recipe_id}/Spinatlasagne.html",
        "preparationTime": 25,
        "isPlus": False,
        "rating": {"rating": 4.64, "numVotes": 1445},
    }
    return {"recipe": recipe | overrides, "score": 1}


def answer(router: respx.Router, *items: dict[str, object], count: int | None = None) -> respx.Route:
    page = {"count": len(items) if count is None else count, "queryId": "", "results": list(items)}
    return router.get(f"{API}/recipes").respond(200, json=page)


async def search(**args: object) -> CallToolResult:
    return await call("search_chefkoch", **{"query": "Lasagne Spinat"} | args)


def hits(result: CallToolResult) -> list[Hit]:
    return SearchResult.model_validate(structured(result)).recipes


def sent(route: respx.Route) -> dict[str, str]:
    return dict(route.calls.last.request.url.params)


async def test_search_is_read_only_and_sends_dishes_and_ingredients(router: respx.Router) -> None:
    route = answer(router, item())

    await search()

    assert sent(route) == {"query": "Lasagne Spinat", "limit": "10", "offset": "0", "orderBy": "2"}
    async with Client(server.build()) as c:
        tool, = [t for t in await c.list_tools() if t.name == "search_chefkoch"]
    assert tool.annotations is not None and tool.annotations.read_only_hint is True


async def test_hit_shows_title_id_link_rating_votes_and_working_time(router: respx.Router) -> None:
    answer(router, item("1231981228220302"))

    result = await search()

    assert (
        "- Spinatlasagne (id `1231981228220302`) · 4,64 von 5 (1445 Stimmen) · 25 min Arbeitszeit"
        " · https://www.chefkoch.de/rezepte/1231981228220302/Spinatlasagne.html"
    ) in text(result)
    assert structured(result)["recipes"] == [
        {
            "id": "1231981228220302",
            "title": "Spinatlasagne",
            "url": "https://www.chefkoch.de/rezepte/1231981228220302/Spinatlasagne.html",
            "rating": 4.64,
            "votes": 1445,
            "working_time_min": 25,
            "plus": False,
        }
    ]


async def test_plus_recipe_is_marked(router: respx.Router) -> None:
    answer(router, item("1"), item("2", isPlus=True))

    result = await search()

    normal, plus = text(result).splitlines()[-2:]
    assert "Plus" not in normal and "(id `2`, Plus)" in plus
    assert [hit.plus for hit in hits(result)] == [False, True]


@pytest.mark.parametrize("rating", [None, {"rating": 0, "numVotes": 0}])
async def test_missing_rating_is_stated(router: respx.Router, rating: dict[str, float] | None) -> None:
    answer(router, item(rating=rating))

    result = await search()

    assert "keine Bewertung" in text(result)
    assert hits(result)[0].rating is None


async def test_missing_working_time_is_stated(router: respx.Router) -> None:
    answer(router, item(preparationTime=0))

    assert "Arbeitszeit nicht angegeben" in text(await search())


async def test_names_total_and_where_to_continue(router: respx.Router) -> None:
    route = answer(router, item("1"), item("2"), count=288)

    result = await search(limit=2, offset=4)

    assert (sent(route)["limit"], sent(route)["offset"]) == ("2", "4")
    assert text(result).startswith("288 Treffer auf Chefkoch, hier 5 bis 6. Weitere mit offset=6.")
    assert (structured(result)["count"], structured(result)["next_offset"]) == (288, 6)


async def test_last_page_offers_no_further_hits(router: respx.Router) -> None:
    answer(router, item(), count=11)

    result = await search(offset=10)

    assert "Weitere" not in text(result)
    assert structured(result)["next_offset"] is None


async def test_no_further_hits_behind_the_last_reachable_one(router: respx.Router) -> None:
    answer(router, item(), count=41584)

    assert structured(await search(limit=1, offset=999))["next_offset"] is None


async def test_offset_beyond_reachable_hits_is_explained_without_request(router: respx.Router) -> None:
    route = answer(router, item())

    with pytest.raises(ToolError, match="nur die ersten 1000 Treffer"):
        await search(offset=1000)
    assert not route.called


@pytest.mark.parametrize(("limit", "accepted"), [(50, True), (51, False), (0, False)])
async def test_up_to_50_hits(router: respx.Router, limit: int, accepted: bool) -> None:
    route = answer(router, item())

    if accepted:
        await search(limit=limit)
        assert sent(route)["limit"] == str(limit)
    else:
        with pytest.raises(ToolError):
            await search(limit=limit)
        assert not route.called


@pytest.mark.parametrize(
    ("filters", "params"),
    [
        ({"minimum_rating": 4.5}, {"minimumRating": "4.5"}),
        ({"maximum_working_time_min": 30}, {"maximumTime": "30"}),
        ({"vegetarian": True}, {"tags": "32"}),
        ({"vegan": True}, {"tags": "57"}),
        ({"vegetarian": True, "vegan": True}, {"tags": "57"}),
        (
            {"minimum_rating": 4, "maximum_working_time_min": 20, "vegetarian": True},
            {"minimumRating": "4.0", "maximumTime": "20", "tags": "32"},
        ),
    ],
)
async def test_filters_alone_and_combined(
    router: respx.Router, filters: dict[str, object], params: dict[str, str]
) -> None:
    route = answer(router, item())

    await search(**filters)

    unfiltered = {"query": "Lasagne Spinat", "limit": "10", "offset": "0", "orderBy": "2"}
    assert sent(route) == unfiltered | params


@pytest.mark.parametrize(("sort", "order_by"), [("relevanz", "2"), ("bewertung", "3"), ("datum", "6")])
async def test_sort_orders(router: respx.Router, sort: str, order_by: str) -> None:
    route = answer(router, item())

    await search(sort=sort)

    assert sent(route)["orderBy"] == order_by


async def test_no_hits_is_a_message_not_an_error(router: respx.Router) -> None:
    answer(router)

    result = await search(query="xqzvwkj")

    assert "Keine Rezepte zu „xqzvwkj“ auf Chefkoch gefunden" in text(result)
    assert structured(result) == {"count": 0, "offset": 0, "next_offset": None, "recipes": []}


async def test_offset_behind_the_last_hit_is_a_message(router: respx.Router) -> None:
    answer(router, count=3)

    assert "3 Treffer auf Chefkoch, ab offset=10 keine weiteren" in text(await search(offset=10))


async def test_blank_query_is_refused(router: respx.Router) -> None:
    route = answer(router, item())

    with pytest.raises(ToolError):
        await search(query="  ")
    assert not route.called


async def test_changed_api_answer_is_explained(router: respx.Router) -> None:
    router.get(f"{API}/recipes").respond(200, json={"hits": []})

    with pytest.raises(ToolError, match="hat sich die API geändert"):
        await search()


async def test_descriptions_separate_cookbook_from_all_of_chefkoch(router: respx.Router) -> None:
    async with Client(server.build()) as c:
        tools = {t.name: t for t in await c.list_tools()}
    instructions = server.build().instructions or ""

    assert "ganz Chefkoch" in tools["search_chefkoch"].description
    assert "search_my_recipes" in tools["search_chefkoch"].description
    assert "eigenen Kochbuch" in tools["search_my_recipes"].description
    assert "search_chefkoch" in tools["search_my_recipes"].description
    assert "search_my_recipes, wenn" in instructions and "search_chefkoch, wenn" in instructions
    time_filter = tools["search_chefkoch"].input_schema["properties"]["maximum_working_time_min"]["description"]
    assert "nur die Arbeitszeit, nicht Back- oder Ruhezeit" in time_filter
