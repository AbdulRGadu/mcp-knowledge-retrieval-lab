# SPDX-License-Identifier: Apache-2.0
"""Offline MCP knowledge retrieval with a fixed per-process scope."""
from __future__ import annotations

import argparse
import re
from dataclasses import dataclass

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import BaseModel


@dataclass(frozen=True)
class Document:
    source_id: str
    tenant: str
    title: str
    text: str


# Synthetic documents with deliberately overlapping search terms.
DOCUMENTS = (
    Document("a-001", "tenant-a", "Travel policy", "Travel refund claims require a receipt within 14 days."),
    Document("a-002", "tenant-a", "Incident response", "Report a service outage to the support team immediately."),
    Document("b-001", "tenant-b", "Travel policy", "Travel refund claims require a receipt within 30 days."),
    Document("b-002", "tenant-b", "Incident response", "The on-call lead coordinates service outage response."),
    Document("public-001", "public", "Service availability", "Service availability is checked every five minutes."),
)
TENANTS = {"tenant-a", "tenant-b"}
STOP = {"a", "an", "and", "are", "for", "how", "is", "of", "on", "the", "to", "what", "when", "within", "with"}
READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.casefold())) - STOP


def _visible(tenant: str) -> tuple[Document, ...]:
    if tenant not in TENANTS:
        raise ValueError("invalid tenant scope")
    return tuple(doc for doc in DOCUMENTS if doc.tenant in {tenant, "public"})


def _record(doc: Document) -> dict[str, str]:
    return {"source_id": doc.source_id, "title": doc.title, "excerpt": doc.text}


def search(tenant: str, query: str, limit: int = 3) -> dict:
    """Authorize before ranking. Return no fabricated sources."""
    visible = _visible(tenant)
    if not isinstance(query, str) or not 1 <= len(query.strip()) <= 200:
        raise ValueError("query must contain 1 to 200 characters")
    if type(limit) is not int or not 1 <= limit <= 5:
        raise ValueError("limit must be an integer from 1 to 5")
    query_words = _tokens(query)
    ranked = sorted(
        ((len(query_words & _tokens(doc.title + " " + doc.text)), doc) for doc in visible),
        key=lambda item: (-item[0], item[1].source_id),
    )
    matches = [_record(doc) for score, doc in ranked if score > 0][:limit]
    return {"status": "found" if matches else "no_evidence", "sources": matches}


def source(tenant: str, source_id: str) -> dict:
    """Unknown and inaccessible IDs intentionally return the same result."""
    visible = _visible(tenant)
    for doc in visible:
        if doc.source_id == source_id:
            return {"status": "found", "source": _record(doc)}
    return {"status": "not_found", "source": None}


class SourceRecord(BaseModel):
    source_id: str
    title: str
    excerpt: str


class SearchResult(BaseModel):
    status: str
    sources: list[SourceRecord]


class CitationResult(BaseModel):
    status: str
    source: SourceRecord | None


def create_server(tenant: str) -> FastMCP:
    _visible(tenant)  # fail closed before starting transport
    server = FastMCP("scoped-knowledge-lab")

    @server.tool(annotations=READ_ONLY)
    def search_knowledge(query: str, limit: int = 3) -> SearchResult:
        """Return authorized source excerpts. No evidence means abstain."""
        return SearchResult.model_validate(search(tenant, query, limit))

    @server.tool(annotations=READ_ONLY)
    def get_source(source_id: str) -> CitationResult:
        """Resolve a source citation within the existing server scope."""
        return CitationResult.model_validate(source(tenant, source_id))

    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tenant", required=True, choices=sorted(TENANTS))
    args = parser.parse_args()
    create_server(args.tenant).run(transport="stdio")
