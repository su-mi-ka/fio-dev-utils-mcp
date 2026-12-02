# -*- coding: utf-8 -*-
"""本物の MCP クライアントで stdio のサーバーを起こし、道具の一覧と一回の呼び出しを通す。"""
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]


def test_stdioで一覧と呼び出しが通る():
    async def run():
        env = dict(os.environ, PYTHONPATH=str(ROOT), PYTHONIOENCODING="utf-8")
        params = StdioServerParameters(command=sys.executable, args=["-X", "utf8", "-m", "fio_dev_utils"], env=env, cwd=str(ROOT))
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()
                names = sorted(t.name for t in (await s.list_tools()).tools)
                res = await s.call_tool("regex_test", {"pattern": r"(\d+)-(\d+)", "text": "12-34"})
                return names, res
    names, res = asyncio.run(asyncio.wait_for(run(), 60))
    assert names == sorted(['regex_test', 'xml_query', 'json_diff', 'hash_file', 'time_convert', 'cron_describe', 'uuid_gen', 'text_stats'])
    assert res.isError is False
    assert '12-34' in res.content[0].text
