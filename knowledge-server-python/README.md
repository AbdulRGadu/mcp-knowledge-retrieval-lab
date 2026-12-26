# Scoped Knowledge Retrieval Lab

An additional, AI-assisted portfolio example created 2026-12-26, built on the official MCP quickstart concept. All records are fictional. The upstream examples and history are retained; this extension is not an official MCP tutorial and has not been submitted upstream.

## Run

Python 3.12 and MCP SDK 1.29.0 (the separately pinned SDK is tested here; upstream examples use SDK v2).

```bash
cd knowledge-server-python
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
python server.py --tenant tenant-a
```

The last command runs an actual MCP stdio server; it waits for JSON-RPC messages. Configure an MCP host with command `python` pointing at the installed environment and args `["/absolute/path/server.py", "--tenant", "tenant-a"]`.

No model, API key, cloud account, or external data is required for calls or tests once dependencies are installed.

## Design and security

```mermaid
flowchart LR
  H[Trusted demo host] -->|Starts process with fixed scope| S[MCP stdio server]
  C[MCP client] -->|query or citation ID| S
  S --> F[Filter by scope first]
  F --> R[Lexical score and bounded top-k]
  R --> O[Structured sources or abstention]
```

- `search_knowledge(query, limit)`: only the fixed tenant's synthetic documents and shared public records can enter ranking. Returns structured source IDs and text excerpts or `no_evidence`; there is no fabricated answer.
- `get_source(source_id)`: resolves a citation within the same scope. Unknown IDs and foreign IDs return identical shapes.
- Query and result-size bounds keep work finite. Ranking is deterministic, and read-only tool annotations describe the contract.
- The tests include an actual SDK client/server handshake and calls over stdio, plus scope spoofing, citation lookup, bounds, abstention and overlapping documents.

## Boundary

This is a local educational retrieval component, not production authentication or a full RAG generator. The trusted launcher chooses the scope; a user with operating-system access can launch another scope. The SDK is not a security boundary on its own. A hosted implementation would derive tenant membership from authenticated identity, implement database-level row authorization, enforce scope on both retrieval and citation endpoints, apply request limits, treat retrieved text as untrusted, and independently evaluate generated answers. No real tenant or client information exists here.

## Attribution

Forked from [modelcontextprotocol/quickstart-resources](https://github.com/modelcontextprotocol/quickstart-resources), baseline commit `f0892c23ef7c2265e6a567997d02276506721aed`. The original extension files in this directory are AI-assisted additions for Abdul Gadu's learning portfolio. Original code uses Apache-2.0; this additional documentation uses CC BY 4.0. The upstream [LICENSE](../LICENSE) preserves applicable original MIT, Apache-2.0 and CC BY 4.0 terms. No claim of authorship over upstream code is made.
