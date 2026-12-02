# -*- coding: utf-8 -*-
from __future__ import annotations

import asyncio

from fio_dev_utils import server
from fio_dev_utils._registry import TOOLS

NAMES = {"regex_test", "xml_query", "json_diff", "hash_file", "time_convert", "cron_describe", "uuid_gen", "text_stats"}


def _call(name, args):
    return asyncio.run(server.call_tool(name, args))


def test_道具が八つ登録される():
    assert set(TOOLS) == NAMES
    tools = asyncio.run(server.list_tools())
    assert {t.name for t in tools} == NAMES
    assert all(t.inputSchema.get("type") == "object" for t in tools)


def test_正規表現():
    r = _call("regex_test", {"pattern": r"(?P<y>\d{4})-(\d{2})", "text": "2026-12 と 2027-01"})
    assert r.isError is False and "2026" in r.content[0].text and "2027" in r.content[0].text


def test_壊れた正規表現は失敗の型で返る():
    r = _call("regex_test", {"pattern": "(", "text": "x"})
    assert r.isError is True


def test_JSONの差分():
    r = _call("json_diff", {"a": '{"x": 1, "y": [1, 2]}', "b": '{"x": 2, "y": [1, 2]}'})
    assert r.isError is False and "x" in r.content[0].text


def test_uuid():
    r = _call("uuid_gen", {"count": 3})
    assert r.isError is False and len([l for l in r.content[0].text.splitlines() if l.count("-") == 4]) >= 3


def test_ファイルのハッシュ(tmp_path):
    p = tmp_path / "a.txt"
    p.write_bytes(b"abc")
    r = _call("hash_file", {"path": str(p), "algos": ["sha256"]})
    assert "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad" in r.content[0].text


def test_無いファイルのハッシュは失敗():
    r = _call("hash_file", {"path": "Z:/無い/ファイル.bin"})
    assert r.isError is True


def test_cron():
    r = _call("cron_describe", {"expr": "0 9 * * 1-5"})
    assert r.isError is False and r.content[0].text


def test_スキーマの外の鍵は落とす():
    r = _call("text_stats", {"text": "あいう\nえお", "知らない鍵": 1})
    assert r.isError is False
