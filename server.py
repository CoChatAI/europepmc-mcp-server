"""Europe PMC MCP server.

Exposes the Europe PMC RESTful Web Service (https://europepmc.org/RestfulWebService)
as MCP tools. Covers search, article metadata, references, citations, database
cross-links, full-text JATS XML, and text-mined annotations.

No authentication required. Set USER_AGENT to identify polite traffic.
"""

from __future__ import annotations

import logging
import os
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("europepmc-mcp")

REST_BASE = "https://www.ebi.ac.uk/europepmc/webservices/rest"
ANNOTATIONS_BASE = "https://www.ebi.ac.uk/europepmc/annotations_api"

USER_AGENT = os.environ.get("USER_AGENT", "CoChat Europe PMC MCP (hello@cochat.ai)")
HTTP_TIMEOUT = float(os.environ.get("HTTP_TIMEOUT", "30"))

mcp = FastMCP(
    "Europe PMC",
    instructions=(
        "Search Europe PMC's 40M+ biomedical/life-sciences abstracts and 8M+ "
        "open-access full texts. Beyond search, you can fetch references, "
        "citation graphs, full-text JATS XML, database cross-links (UniProt, "
        "ChEMBL, EMBL), and text-mined annotations (genes, diseases, chemicals)."
    ),
    dependencies=["httpx"],
)


def _client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=HTTP_TIMEOUT,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        follow_redirects=True,
    )


async def _get_json(url: str, params: dict[str, Any] | None = None) -> dict:
    async with _client() as c:
        r = await c.get(url, params=params)
        r.raise_for_status()
        return r.json()


async def _get_text(url: str, params: dict[str, Any] | None = None) -> str:
    async with _client() as c:
        r = await c.get(url, params=params)
        r.raise_for_status()
        return r.text


@mcp.tool()
async def search_articles(
    query: str,
    result_type: str = "lite",
    page_size: int = 25,
    cursor_mark: str = "*",
    sort: str | None = None,
) -> dict:
    """Search Europe PMC.

    Args:
        query: Lucene query string. Supports field qualifiers like AUTH:"Smith J",
            JOURNAL:Nature, PUB_YEAR:[2020 TO 2024], OPEN_ACCESS:y, HAS_FT:y.
            Plain text terms search title+abstract+keywords.
        result_type: "lite" (default; id/title/authors/journal/year/abstract),
            "core" (adds references count, MeSH terms, full text URLs), or
            "idlist" (just IDs).
        page_size: Results per page (1-1000, default 25).
        cursor_mark: Pagination cursor. First page uses "*"; subsequent pages
            use the value from the previous response's nextCursorMark.
        sort: Optional sort, e.g. "CITED desc", "P_PDATE_D desc" (newest first),
            "AUTH_FIRST asc". Default = relevance.

    Returns: dict with hitCount, nextCursorMark, and resultList.result[].
    """
    params: dict[str, Any] = {
        "query": query,
        "format": "json",
        "resultType": result_type,
        "pageSize": max(1, min(int(page_size), 1000)),
        "cursorMark": cursor_mark,
    }
    if sort:
        params["sort"] = sort
    return await _get_json(f"{REST_BASE}/search", params)


@mcp.tool()
async def get_article(source: str, ext_id: str) -> dict:
    """Fetch full metadata for one article.

    Args:
        source: Repository code. Common values: MED (PubMed), PMC (PubMed Central),
            PPR (preprint), AGR (AGRICOLA), CBA (Chinese Biological Abstracts),
            ETH (EThOS), HIR (NICE), CTX (CiteXplore), PAT (patent).
        ext_id: External ID matching the source. For MED use PMID (e.g. "12345678");
            for PMC use the PMC accession including the prefix (e.g. "PMC1234567").

    Returns: Full article record. Includes title, authors, abstract, journal,
        DOI, references count, isOpenAccess, fullTextUrlList when available.
    """
    data = await _get_json(
        f"{REST_BASE}/article/{source}/{ext_id}",
        {"resultType": "core", "format": "json"},
    )
    return data


@mcp.tool()
async def get_references(
    source: str, ext_id: str, page_size: int = 25, page: int = 1
) -> dict:
    """List the works this article cites.

    Args:
        source: Repository code (see get_article).
        ext_id: External ID matching the source.
        page_size: Results per page (1-1000, default 25).
        page: 1-indexed page number.

    Returns: dict with hitCount and referenceList.reference[] entries containing
        title, authors, journal, year, citedOrder, and (when matched) the
        Europe PMC source+id of the cited paper.
    """
    return await _get_json(
        f"{REST_BASE}/{source}/{ext_id}/references",
        {
            "format": "json",
            "pageSize": max(1, min(int(page_size), 1000)),
            "page": max(1, int(page)),
        },
    )


@mcp.tool()
async def get_citations(
    source: str, ext_id: str, page_size: int = 25, page: int = 1
) -> dict:
    """List the works that cite this article.

    Args:
        source: Repository code (see get_article).
        ext_id: External ID matching the source.
        page_size: Results per page (1-1000, default 25).
        page: 1-indexed page number.

    Returns: dict with hitCount and citationList.citation[] entries.
    """
    return await _get_json(
        f"{REST_BASE}/{source}/{ext_id}/citations",
        {
            "format": "json",
            "pageSize": max(1, min(int(page_size), 1000)),
            "page": max(1, int(page)),
        },
    )


@mcp.tool()
async def get_database_links(
    source: str, ext_id: str, db: str | None = None
) -> dict:
    """List cross-references to external databases.

    Args:
        source: Repository code (see get_article).
        ext_id: External ID matching the source.
        db: Optional filter. Examples: "UNIPROT", "CHEMBL", "EMBL", "INTERPRO",
            "PDB", "OMIM", "REFSEQ". Omit to get all linked databases.

    Returns: dict with hitCount and dbCrossReferenceList.dbCrossReference[]
        grouped by database, each containing accession IDs linked into the
        external system.
    """
    params: dict[str, Any] = {"format": "json"}
    if db:
        params["database"] = db
    return await _get_json(
        f"{REST_BASE}/{source}/{ext_id}/databaseLinks", params
    )


@mcp.tool()
async def get_fulltext_xml(pmcid: str) -> str:
    """Fetch full text in JATS XML for an open-access PMC article.

    Args:
        pmcid: PMC accession including prefix, e.g. "PMC1234567".

    Returns: JATS XML string. Raises if the article is not open access.
        For large papers the response can be hundreds of KB — downstream code
        should chunk or excerpt rather than passing the whole body to an LLM.
    """
    return await _get_text(f"{REST_BASE}/{pmcid}/fullTextXML")


@mcp.tool()
async def get_annotations(
    article_ids: list[str],
    type: str | None = None,
    section: str | None = None,
) -> list[dict]:
    """Fetch text-mined annotations for one or more articles.

    Returns entities (genes, proteins, chemicals, diseases, organisms,
    accession numbers) detected in the article by Europe PMC's text-mining
    pipeline. This is the data-mining differentiator that plain bibliographic
    APIs do not provide.

    Args:
        article_ids: List of "SOURCE:ID" strings, e.g. ["MED:12345678",
            "PMC:PMC1234567"]. Up to 8 IDs per request.
        type: Optional annotation type filter. Common values: "Gene_Proteins",
            "Chemicals", "Diseases", "Organisms", "Accession Numbers",
            "Gene Ontology", "Cell".
        section: Optional section filter, e.g. "Title", "Abstract",
            "Introduction", "Results", "Discussion", "Methods".

    Returns: List of dicts, one per article, with annotations grouped by type.
    """
    ids = ",".join(article_ids[:8])
    params: dict[str, Any] = {"articleIds": ids, "format": "JSON"}
    if type:
        params["type"] = type
    if section:
        params["section"] = section
    async with _client() as c:
        r = await c.get(
            f"{ANNOTATIONS_BASE}/annotationsByArticleIds", params=params
        )
        r.raise_for_status()
        return r.json()


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
