# Europe PMC MCP Server

An [MCP](https://modelcontextprotocol.io/) server exposing the [Europe PMC RESTful Web Service](https://europepmc.org/RestfulWebService) — 40M+ biomedical/life-sciences abstracts, 8M+ open-access full texts, and a text-mining annotation API for genes, diseases, chemicals, and other entities.

Built by [CoChat](https://cochat.ai) and used in production via the [stdio-to-stream MCP proxy](https://github.com/CoChatAI/stdio-to-stream-mcp-proxy). MIT-licensed — drop into any MCP-compatible client.

## What you get

| Tool | Purpose |
| --- | --- |
| `search_articles` | Lucene-style search of titles/abstracts/keywords with field qualifiers and cursorMark pagination |
| `get_article` | Full metadata for one article (PMID / PMC / preprint / etc.) |
| `get_references` | Works cited by an article |
| `get_citations` | Works that cite an article |
| `get_database_links` | Cross-references to UniProt, ChEMBL, EMBL, PDB, OMIM, etc. |
| `get_fulltext_xml` | JATS XML full text for open-access PMC papers |
| `get_annotations` | Text-mined entity annotations (genes, diseases, chemicals, organisms) — the differentiator |

## Install & run

Requires Python 3.10+.

```bash
git clone https://github.com/CoChatAI/europepmc-mcp-server.git
cd europepmc-mcp-server
uv venv && . .venv/bin/activate
uv pip install .
python server.py
```

Or in one line via `uvx`:

```bash
uvx --from git+https://github.com/CoChatAI/europepmc-mcp-server europepmc-mcp-server
```

The server speaks MCP over stdio. Wire it into Claude Desktop, [Continue.dev](https://continue.dev), or any other MCP client.

## Configuration

| Env var | Default | Purpose |
| --- | --- | --- |
| `USER_AGENT` | `CoChat Europe PMC MCP (hello@cochat.ai)` | Sent on every request — Europe PMC asks for a polite identifier |
| `HTTP_TIMEOUT` | `30` | Seconds before HTTP requests time out |

No authentication required — Europe PMC is a public service. Be a good citizen at scale (>10 req/s sustained) and contact Europe PMC if you plan to hammer it.

## Example: find recent CRISPR papers and the genes they mention

```python
# tools/call: search_articles
{"query": "CRISPR off-target", "sort": "P_PDATE_D desc", "page_size": 5}

# tools/call: get_annotations
{"article_ids": ["MED:38000000"], "type": "Gene_Proteins"}
```

## Smoke tests

```bash
uv pip install -r requirements-dev.txt
pytest tests/ -v
```

The smoke tests hit the live API. Skip them in CI with `pytest -m "not live"`.

## License

MIT — see [LICENSE](LICENSE).
