# SPDX-License-Identifier: Apache-2.0
import asyncio
import json
from pathlib import Path
import sys
import unittest

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from server import search, source


class RetrievalTests(unittest.TestCase):
    def test_overlapping_documents_are_scoped(self):
        self.assertEqual([d["source_id"] for d in search("tenant-a", "travel refund")["sources"]], ["a-001"])
        self.assertEqual([d["source_id"] for d in search("tenant-b", "travel refund")["sources"]], ["b-001"])

    def test_shared_documents(self):
        for tenant in ("tenant-a", "tenant-b"):
            self.assertIn("public-001", [d["source_id"] for d in search(tenant, "service availability")["sources"]])

    def test_no_evidence(self):
        self.assertEqual(search("tenant-a", "unicorn", 2), {"status": "no_evidence", "sources": []})
        self.assertEqual(search("tenant-a", "what is the", 3)["status"], "no_evidence")

    def test_foreign_source_hidden(self):
        self.assertEqual(source("tenant-a", "b-001"), source("tenant-a", "unknown"))
        self.assertEqual(source("tenant-b", "a-001")["status"], "not_found")

    def test_scope_validated(self):
        for tenant in ("public", "", "tenant-c"):
            with self.assertRaises(ValueError):
                search(tenant, "refund")
            with self.assertRaises(ValueError):
                source(tenant, "public-001")

    def test_query_and_limit_bounds(self):
        for query, limit in (("", 3), (" " * 2, 3), ("x" * 201, 3), ("refund", 0), ("refund", 6), ("refund", True)):
            with self.assertRaises(ValueError):
                search("tenant-a", query, limit)

    def test_deterministic_top_k(self):
        a = search("tenant-a", "service", 1)
        self.assertEqual(len(a["sources"]), 1)
        self.assertEqual(a, search("tenant-a", "service", 1))


class ProtocolTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_stdio_session(self):
        path = Path(__file__).with_name("server.py")
        params = StdioServerParameters(command=sys.executable, args=[str(path), "--tenant", "tenant-a"])
        async with asyncio.timeout(12):
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    tools = {tool.name: tool for tool in (await session.list_tools()).tools}
                    self.assertEqual(set(tools), {"search_knowledge", "get_source"})
                    self.assertTrue(tools["search_knowledge"].annotations.readOnlyHint)
                    self.assertNotIn("tenant", tools["search_knowledge"].inputSchema["properties"])
                    result = await session.call_tool("search_knowledge", arguments={"query": "travel refund"})
                    self.assertFalse(result.isError)
                    data = result.structuredContent
                    self.assertEqual([doc["source_id"] for doc in data["sources"]], ["a-001"])
                    self.assertNotIn("30 days", json.dumps(data))
                    foreign = await session.call_tool("get_source", arguments={"source_id": "b-001"})
                    unknown = await session.call_tool("get_source", arguments={"source_id": "missing"})
                    self.assertEqual(foreign.structuredContent, unknown.structuredContent)
                    spoof = await session.call_tool("search_knowledge", arguments={"query": "travel refund", "tenant": "tenant-b"})
                    if not spoof.isError:
                        self.assertEqual([d["source_id"] for d in spoof.structuredContent["sources"]], ["a-001"])
                    invalid = await session.call_tool("search_knowledge", arguments={"query": "refund", "limit": 99})
                    self.assertTrue(invalid.isError)


if __name__ == "__main__":
    unittest.main()
