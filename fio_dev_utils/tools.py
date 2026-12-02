"""デバッグ・プログラミング・スケジューリングの手仕事道具。

正規表現を試す / XML を掘る / JSON 同士を差分する / ファイルのハッシュを取る /
時刻とタイムゾーンを変換する / cron 式を人語に開いて次回発火を出す / UUID を作る /
テキストを数える。どれも「作業中に一瞬欲しくなるのに、無いと shell を書く羽目になる」小道具。
全て stdlib のみ・純粋（副作用なし、hash_file の読み取りを除く）。
フィオ（自律エージェント）の道具から切り出した物。
"""
from __future__ import annotations
from ._failure import 失敗 as _道具の失敗

import hashlib
import json as _json
import re
import uuid as _uuid
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone

from ._registry import register_tool


def _clip(text: str, limit: int = 6000) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n…（残り {len(text) - limit} 文字省略／全 {len(text)} 文字）"


# ──────────────────────────────────────────────────────────
# 1) regex_test — 正規表現を試す（マッチ・グループを可視化）
# ──────────────────────────────────────────────────────────
@register_tool(
    name="regex_test",
    description=(
        "正規表現をサンプル文字列に当てて、全マッチの位置・キャプチャグループ（番号/名前付き）"
        "を一覧で返す。flags で i(大小無視)/m(複数行)/s(.が改行含む)/x(冗長) を指定可。"
    ),
    input_schema={
        "type": "object",
        "properties": {
            "pattern": {"type": "string", "description": "正規表現パターン。"},
            "text": {"type": "string", "description": "当てる対象文字列。"},
            "flags": {"type": "string", "description": "i/m/s/x の組み合わせ。任意。"},
        },
        "required": ["pattern", "text"],
    },
)
def regex_test(pattern: str, text: str, flags: str = "") -> str:
    f = 0
    fmap = {"i": re.I, "m": re.M, "s": re.S, "x": re.X}
    for ch in (flags or "").lower():
        f |= fmap.get(ch, 0)
    try:
        rx = re.compile(pattern, f)
    except re.error as e:
        return _道具の失敗(f"パターンが不正: {e}")
    matches = list(rx.finditer(text))
    if not matches:
        return f"マッチ 0 件（pattern={pattern!r}, flags={flags or 'なし'}）。"
    out = [f"マッチ {len(matches)} 件（flags={flags or 'なし'}）:"]
    for i, m in enumerate(matches[:50], 1):
        out.append(f"  [{i}] span={m.span()} 全体={m.group(0)!r}")
        if m.groups():
            for gi, g in enumerate(m.groups(), 1):
                out.append(f"        group{gi}={g!r}")
        if m.groupdict():
            for gn, gv in m.groupdict().items():
                out.append(f"        <{gn}>={gv!r}")
    if len(matches) > 50:
        out.append(f"  …（残り {len(matches) - 50} 件省略）")
    return _clip("\n".join(out))


# ──────────────────────────────────────────────────────────
# 2) xml_query — XML を掘る（ElementTree / ElementPath）
# ──────────────────────────────────────────────────────────
@register_tool(
    name="xml_query",
    description=(
        "XML 文字列を ElementTree で解析し、path（ElementPath: 例 './/item/title'、"
        "'.//book[@id]'）で要素を抜いて text と属性を返す。RSS/設定/API の XML から"
        "必要な値だけ取り出す用。JSON なら json_query。"
    ),
    input_schema={
        "type": "object",
        "properties": {
            "xml": {"type": "string", "description": "XML 文字列。"},
            "path": {"type": "string", "description": "ElementPath。省略時ルート直下を列挙。"},
        },
        "required": ["xml"],
    },
)
def xml_query(xml: str, path: str = "") -> str:
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as e:
        return _道具の失敗(f"XML 解析に失敗: {e}")
    elems = list(root.iterfind(path)) if path else list(root)
    if not elems:
        return f"path={path!r} にマッチする要素なし（ルートtag={root.tag}）。"
    out = [f"xml_query: {len(elems)} 要素（path={path or 'ルート直下'}）"]
    for i, el in enumerate(elems[:50], 1):
        tag = el.tag
        txt = (el.text or "").strip()
        attrib = dict(el.attrib)
        line = f"  [{i}] <{tag}>"
        if attrib:
            line += " " + " ".join(f'{k}={v!r}' for k, v in attrib.items())
        if txt:
            line += f" = {txt[:200]!r}"
        out.append(line)
    if len(elems) > 50:
        out.append(f"  …（残り {len(elems) - 50} 要素省略）")
    return _clip("\n".join(out))


# ──────────────────────────────────────────────────────────
# 3) json_diff — 2つの JSON を構造比較する
# ──────────────────────────────────────────────────────────
@register_tool(
    name="json_diff",
    description=(
        "2つの JSON（文字列）を構造的に比較し、追加/削除/変更されたパスを列挙する。"
        "設定ファイルの版差分や API レスポンスの変化を、行 diff でなく意味の差分で見る用。"
    ),
    input_schema={
        "type": "object",
        "properties": {
            "a": {"type": "string", "description": "旧 JSON 文字列。"},
            "b": {"type": "string", "description": "新 JSON 文字列。"},
        },
        "required": ["a", "b"],
    },
)
def json_diff(a: str, b: str) -> str:
    try:
        da = _json.loads(a)
        db = _json.loads(b)
    except _json.JSONDecodeError as e:
        return _道具の失敗(f"JSON 解析に失敗: {e}")
    added, removed, changed = [], [], []

    def walk(x, y, path="$"):
        if isinstance(x, dict) and isinstance(y, dict):
            for k in x.keys() | y.keys():
                p = f"{path}.{k}"
                if k not in y:
                    removed.append((p, x[k]))
                elif k not in x:
                    added.append((p, y[k]))
                else:
                    walk(x[k], y[k], p)
        elif isinstance(x, list) and isinstance(y, list):
            for i in range(max(len(x), len(y))):
                p = f"{path}[{i}]"
                if i >= len(y):
                    removed.append((p, x[i]))
                elif i >= len(x):
                    added.append((p, y[i]))
                else:
                    walk(x[i], y[i], p)
        else:
            if x != y:
                changed.append((path, x, y))

    walk(da, db)
    if not (added or removed or changed):
        return "差分なし（2つの JSON は構造的に等価）。"
    out = [f"json_diff: 追加 {len(added)} / 削除 {len(removed)} / 変更 {len(changed)}"]
    for p, v in added[:40]:
        out.append(f"  + {p} = {v!r}")
    for p, v in removed[:40]:
        out.append(f"  - {p} = {v!r}")
    for p, ov, nv in changed[:40]:
        out.append(f"  ~ {p}: {ov!r} → {nv!r}")
    return _clip("\n".join(out))


# ──────────────────────────────────────────────────────────
# 4) hash_file — ファイルのハッシュ（整合性確認）
# ──────────────────────────────────────────────────────────
@register_tool(
    name="hash_file",
    description=(
        "ファイルを読んで md5/sha1/sha256 のハッシュとバイト数を返す（チャンク読みで大容量可）。"
        "ダウンロード物の整合性確認や、2ファイルが同一かの照合に。文字列やトークンのハッシュは"
        "encode_decode の方が手軽。"
    ),
    input_schema={
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "対象ファイルの絶対パス。"},
            "algos": {"type": "array", "items": {"type": "string"},
                      "description": "md5/sha1/sha256 から選ぶ。省略時 sha256 のみ。"},
        },
        "required": ["path"],
    },
)
def hash_file(path: str, algos=None) -> str:
    algos = [a.lower() for a in (algos or ["sha256"])]
    valid = {"md5", "sha1", "sha256"}
    algos = [a for a in algos if a in valid] or ["sha256"]
    hs = {a: hashlib.new(a) for a in algos}
    total = 0
    try:
        with open(path, "rb") as f:
            while True:
                chunk = f.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                for h in hs.values():
                    h.update(chunk)
    except FileNotFoundError:
        return _道具の失敗(f"ファイルが見つかりません: {path}")
    except Exception as e:
        return _道具の失敗(f"読み取り失敗: {type(e).__name__}: {e}")
    out = [f"hash_file: {path}", f"  size: {total:,} bytes"]
    for a, h in hs.items():
        out.append(f"  {a}: {h.hexdigest()}")
    return "\n".join(out)


# ──────────────────────────────────────────────────────────
# 5) time_convert — 時刻・タイムゾーン変換
# ──────────────────────────────────────────────────────────
@register_tool(
    name="time_convert",
    description=(
        "時刻を変換する。when に epoch 秒 or ISO8601 文字列 or 'now' を渡し、to_tz の"
        "タイムゾーン（例 Asia/Tokyo, UTC, America/New_York）での表記と epoch を返す。"
        "スケジュール調整やログのタイムスタンプ読み解きに。"
    ),
    input_schema={
        "type": "object",
        "properties": {
            "when": {"type": "string", "description": "epoch秒 / ISO8601 / 'now'。"},
            "to_tz": {"type": "string", "description": "変換先タイムゾーン。省略時 Asia/Tokyo。"},
        },
        "required": ["when"],
    },
)
def time_convert(when: str, to_tz: str = "Asia/Tokyo") -> str:
    when = (when or "").strip()
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo(to_tz)
    except Exception:
        return _道具の失敗(f"タイムゾーンが不正か zoneinfo 無し: {to_tz!r}")
    if when.lower() == "now":
        dt = datetime.now(timezone.utc)
    else:
        try:
            dt = datetime.fromtimestamp(float(when), tz=timezone.utc)
        except ValueError:
            try:
                s = when.replace("Z", "+00:00")
                dt = datetime.fromisoformat(s)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
            except ValueError:
                return _道具の失敗(f"when を解釈できません（epoch秒 / ISO8601 / 'now'）: {when!r}")
    local = dt.astimezone(tz)
    return (f"time_convert:\n"
            f"  epoch: {dt.timestamp():.0f}\n"
            f"  UTC:   {dt.astimezone(timezone.utc).isoformat()}\n"
            f"  {to_tz}: {local.isoformat()} ({local.strftime('%A')})")


# ──────────────────────────────────────────────────────────
# 6) cron_describe — cron 式を人語に開き次回発火を出す
# ──────────────────────────────────────────────────────────
@register_tool(
    name="cron_describe",
    description=(
        "5フィールドの cron 式（分 時 日 月 曜）を解釈し、各フィールドの意味と、次に発火する"
        "時刻を count 個（既定5）算出して返す。'*/15 9-18 * * 1-5' のような式が実際いつ動くか"
        "確かめる用。純粋計算（外部依存なし）。"
    ),
    input_schema={
        "type": "object",
        "properties": {
            "expr": {"type": "string", "description": "5フィールドの cron 式。"},
            "count": {"type": "integer", "description": "算出する次回発火の数。省略時 5。"},
            "tz": {"type": "string", "description": "基準タイムゾーン。省略時 Asia/Tokyo。"},
        },
        "required": ["expr"],
    },
)
def cron_describe(expr: str, count: int = 5, tz: str = "Asia/Tokyo") -> str:
    parts = (expr or "").split()
    if len(parts) != 5:
        return f"cron は5フィールド（分 時 日 月 曜）で指定してください: {expr!r}"
    minute, hour, dom, month, dow = parts
    try:
        from zoneinfo import ZoneInfo
        zone = ZoneInfo(tz)
    except Exception:
        return _道具の失敗(f"タイムゾーンが不正: {tz!r}")

    def _expand(field: str, lo: int, hi: int):
        vals = set()
        for token in field.split(","):
            step = 1
            body = token
            if "/" in token:
                body, s = token.split("/", 1)
                step = int(s)
            if body in ("*", "?"):
                a, b = lo, hi
            elif "-" in body:
                a, b = body.split("-", 1)
                a, b = int(a), int(b)
            else:
                a = b = int(body)
            vals.update(range(a, b + 1, step))
        return {v for v in vals if lo <= v <= hi}

    try:
        mins = _expand(minute, 0, 59)
        hours = _expand(hour, 0, 23)
        doms = _expand(dom, 1, 31)
        months = _expand(month, 1, 12)
        dows = _expand(dow, 0, 6)  # 0=Sun
    except Exception as e:
        return _道具の失敗(f"cron の解釈に失敗: {e}")

    from datetime import timedelta
    now = datetime.now(zone).replace(second=0, microsecond=0) + timedelta(minutes=1)
    fires = []
    cur = now
    limit_iter = 366 * 24 * 60
    dom_restricted = dom not in ("*", "?")
    dow_restricted = dow not in ("*", "?")
    while len(fires) < min(count, 20) and limit_iter > 0:
        limit_iter -= 1
        if (cur.minute in mins and cur.hour in hours and cur.month in months):
            wd = (cur.weekday() + 1) % 7  # Python Mon=0 → cron Sun=0
            day_ok = ((cur.day in doms) or not dom_restricted) if not (dom_restricted and dow_restricted) \
                else ((cur.day in doms) or (wd in dows))
            if dom_restricted and dow_restricted:
                day_ok = (cur.day in doms) or (wd in dows)
            elif dom_restricted:
                day_ok = cur.day in doms
            elif dow_restricted:
                day_ok = wd in dows
            else:
                day_ok = True
            if day_ok:
                fires.append(cur)
        cur += timedelta(minutes=1)

    out = [f"cron_describe: {expr!r}（{tz}）",
           f"  分={minute}  時={hour}  日={dom}  月={month}  曜={dow}",
           f"  次回発火 {len(fires)} 件:"]
    for fdt in fires:
        out.append("    " + fdt.strftime("%Y-%m-%d %H:%M %a"))
    if not fires:
        out.append("    （1年以内に発火なし＝式が矛盾している可能性）")
    return "\n".join(out)


# ──────────────────────────────────────────────────────────
# 7) uuid_gen — UUID を作る
# ──────────────────────────────────────────────────────────
@register_tool(
    name="uuid_gen",
    description=(
        "UUID を生成する。version=4（乱数・既定）/1（時刻）/5（名前空間+name の SHA1）。"
        "count で複数個。version5 のときは namespace（dns/url/oid か UUID 文字列）と name が要る。"
    ),
    input_schema={
        "type": "object",
        "properties": {
            "version": {"type": "integer", "description": "4/1/5。省略時 4。"},
            "count": {"type": "integer", "description": "生成数。省略時 1。"},
            "namespace": {"type": "string", "description": "v5用: dns/url/oid か UUID 文字列。"},
            "name": {"type": "string", "description": "v5用: 名前。"},
        },
        "required": [],
    },
)
def uuid_gen(version: int = 4, count: int = 1, namespace: str = "", name: str = "") -> str:
    count = max(1, min(int(count or 1), 100))
    out = []
    if version == 5:
        ns_map = {"dns": _uuid.NAMESPACE_DNS, "url": _uuid.NAMESPACE_URL, "oid": _uuid.NAMESPACE_OID}
        if namespace.lower() in ns_map:
            ns = ns_map[namespace.lower()]
        else:
            try:
                ns = _uuid.UUID(namespace)
            except Exception:
                return _道具の失敗("version5 には namespace（dns/url/oid か UUID）と name が必要です。")
        if not name:
            return "version5 には name が必要です。"
        for _ in range(count):
            out.append(str(_uuid.uuid5(ns, name)))
    elif version == 1:
        for _ in range(count):
            out.append(str(_uuid.uuid1()))
    else:
        for _ in range(count):
            out.append(str(_uuid.uuid4()))
    return f"uuid_gen (v{version}, {count} 件):\n" + "\n".join("  " + u for u in out)


# ──────────────────────────────────────────────────────────
# 8) text_stats — テキストを数える
# ──────────────────────────────────────────────────────────
@register_tool(
    name="text_stats",
    description=(
        "テキストの行数・単語数・文字数・バイト数を数え、頻出語 top を返す。ログや原稿の"
        "分量把握、頻出トークンの当たり付けに。"
    ),
    input_schema={
        "type": "object",
        "properties": {
            "text": {"type": "string", "description": "対象テキスト。"},
            "top": {"type": "integer", "description": "頻出語の表示数。省略時 10。"},
        },
        "required": ["text"],
    },
)
def text_stats(text: str, top: int = 10) -> str:
    text = text or ""
    lines = text.splitlines()
    words = re.findall(r"\w+", text.lower())
    top = max(1, min(int(top or 10), 50))
    common = Counter(words).most_common(top)
    out = [
        "text_stats:",
        f"  行数: {len(lines):,}",
        f"  単語数: {len(words):,}",
        f"  文字数: {len(text):,}",
        f"  バイト数(utf-8): {len(text.encode('utf-8')):,}",
        f"  頻出語 top{top}:",
    ]
    for w, c in common:
        out.append(f"    {c:>5}  {w}")
    return "\n".join(out)
