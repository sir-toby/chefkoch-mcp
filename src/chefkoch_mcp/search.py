from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from .client import ChefkochClient, ChefkochError
from .recipe import format_amount

DEFAULT_LIMIT = 10
MAX_LIMIT = 50
REACHABLE_HITS = 1000

VEGETARIAN_TAG = 32
VEGAN_TAG = 57

SortOrder = Literal["relevanz", "bewertung", "datum"]
ORDER_BY: dict[SortOrder, int] = {"relevanz": 2, "bewertung": 3, "datum": 6}


class SearchRequest(BaseModel):
    query: str
    limit: int = DEFAULT_LIMIT
    offset: int = 0
    minimum_rating: float | None = None
    maximum_working_time_min: int | None = None
    vegetarian: bool = False
    vegan: bool = False
    sort: SortOrder = "relevanz"


class Hit(BaseModel):
    id: str
    title: str
    url: str
    rating: float | None
    votes: int
    working_time_min: int | None
    plus: bool


class SearchResult(BaseModel):
    count: int
    offset: int
    next_offset: int | None
    recipes: list[Hit]


class _ApiRating(BaseModel):
    rating: float | None = None
    votes: int = Field(default=0, alias="numVotes")


class _ApiRecipe(BaseModel):
    id: str
    title: str
    url: str = Field(alias="siteUrl")
    plus: bool = Field(alias="isPlus")
    rating: _ApiRating | None = None
    working_time_min: int | None = Field(default=None, alias="preparationTime")


class _ApiItem(BaseModel):
    recipe: _ApiRecipe


class _ApiPage(BaseModel):
    count: int
    results: list[_ApiItem]


async def search(client: ChefkochClient, request: SearchRequest) -> SearchResult:
    if request.offset >= REACHABLE_HITS:
        raise ChefkochError(
            f"Chefkoch gibt nur die ersten {REACHABLE_HITS} Treffer heraus. "
            "Die Suche mit einem genaueren Begriff oder Filtern eingrenzen."
        )
    data = await client.get(
        "/recipes",
        query=request.query,
        limit=request.limit,
        offset=request.offset,
        minimumRating=request.minimum_rating,
        maximumTime=request.maximum_working_time_min,
        tags=_diet_tag(request),
        orderBy=ORDER_BY[request.sort],
    )
    try:
        page = _ApiPage.model_validate(data)
    except ValidationError as e:
        raise ChefkochError("Chefkoch-Suche antwortet anders als erwartet - hat sich die API geändert?") from e
    seen = request.offset + len(page.results)
    more = bool(page.results) and seen < min(page.count, REACHABLE_HITS)
    return SearchResult(
        count=page.count,
        offset=request.offset,
        next_offset=seen if more else None,
        recipes=[_hit(item.recipe) for item in page.results],
    )


def to_text(result: SearchResult, query: str) -> str:
    if result.count == 0:
        return f"Keine Rezepte zu „{query}“ auf Chefkoch gefunden. Anderen Begriff oder weniger Filter versuchen."
    total = f"{result.count} Treffer auf Chefkoch"
    if not result.recipes:
        return f"{total}, ab offset={result.offset} keine weiteren."
    headline = f"{total}, hier {result.offset + 1} bis {result.offset + len(result.recipes)}."
    if result.next_offset is not None:
        headline += f" Weitere mit offset={result.next_offset}."
    return "\n".join([headline, "", *(_hit_line(hit) for hit in result.recipes)])


def _diet_tag(request: SearchRequest) -> int | None:
    if request.vegan:
        return VEGAN_TAG
    return VEGETARIAN_TAG if request.vegetarian else None


def _hit(recipe: _ApiRecipe) -> Hit:
    rated = recipe.rating if recipe.rating and recipe.rating.rating and recipe.rating.votes else None
    return Hit(
        id=recipe.id,
        title=recipe.title.strip(),
        url=recipe.url,
        rating=rated.rating if rated else None,
        votes=rated.votes if rated else 0,
        working_time_min=recipe.working_time_min or None,
        plus=recipe.plus,
    )


def _hit_line(hit: Hit) -> str:
    title = f"{hit.title} (id `{hit.id}`{', Plus' if hit.plus else ''})"
    return "- " + " · ".join([title, _rating_text(hit), _working_time_text(hit), hit.url])


def _rating_text(hit: Hit) -> str:
    if hit.rating is None:
        return "keine Bewertung"
    return f"{format_amount(hit.rating)} von 5 ({hit.votes} {'Stimme' if hit.votes == 1 else 'Stimmen'})"


def _working_time_text(hit: Hit) -> str:
    if hit.working_time_min is None:
        return "Arbeitszeit nicht angegeben"
    return f"{hit.working_time_min} min Arbeitszeit"
