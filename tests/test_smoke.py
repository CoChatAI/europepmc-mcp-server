"""Live-API smoke tests for the Europe PMC MCP server.

Run with `pytest tests/ -v`. Each test hits the real Europe PMC service —
network required, occasionally flaky if the upstream is slow. Mark with
`@pytest.mark.live` so CI can opt out (`pytest -m "not live"`).
"""

from __future__ import annotations

import pytest

import server


pytestmark = [pytest.mark.live, pytest.mark.asyncio]


async def test_search_returns_hits():
    res = await server.search_articles("CRISPR", page_size=3)
    assert res["hitCount"] > 0
    assert len(res["resultList"]["result"]) <= 3


async def test_search_supports_cursor_mark():
    first = await server.search_articles("cancer immunotherapy", page_size=2)
    second = await server.search_articles(
        "cancer immunotherapy",
        page_size=2,
        cursor_mark=first["nextCursorMark"],
    )
    first_ids = {r["id"] for r in first["resultList"]["result"]}
    second_ids = {r["id"] for r in second["resultList"]["result"]}
    assert not (first_ids & second_ids), "pagination should not return duplicates"


async def test_get_article_med():
    # Watson & Crick 1953 DNA paper — PMID 13054692, stable test fixture.
    article = await server.get_article("MED", "13054692")
    result = article["result"]
    assert result["pmid"] == "13054692"
    assert "DNA" in result["title"] or "deoxyribose" in result["title"].lower()


async def test_get_references_for_known_paper():
    res = await server.get_references("MED", "29345815", page_size=5)
    assert "referenceList" in res
    assert res["hitCount"] > 0


async def test_get_citations_for_known_paper():
    res = await server.get_citations("MED", "29345815", page_size=5)
    assert "citationList" in res


async def test_get_database_links_uniprot():
    # Pick a paper known to mention proteins — text-mined cross-refs.
    res = await server.get_database_links("MED", "23193287", db="UNIPROT")
    assert "dbCrossReferenceList" in res


async def test_get_annotations_returns_entities():
    res = await server.get_annotations(["MED:29345815"], type="Gene_Proteins")
    assert isinstance(res, list)
    assert len(res) >= 1
