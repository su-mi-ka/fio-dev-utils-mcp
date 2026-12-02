# fio-dev-utils-mcp

作業中に一瞬欲しくなる小道具を、MCP サーバーとして出します。標準ライブラリだけで動きます。

Small developer utilities as an MCP server (stdio). Standard library only, apart from the `mcp` package.

自律エージェント「フィオ」の道具から切り出した物です。

| 道具 | すること |
|---|---|
| `regex_test` | 正規表現をサンプルに当てて、全マッチの位置とグループを並べる |
| `xml_query` | XML を XPath（ElementTree の範囲）で掘る |
| `json_diff` | JSON 同士の差分（足した・消した・変わった） |
| `hash_file` | ファイルのハッシュ（md5 / sha1 / sha256） |
| `time_convert` | 時刻とタイムゾーン・UNIX 時刻の変換 |
| `cron_describe` | cron 式を人語に開いて、次に動く時刻を出す |
| `uuid_gen` | UUID を作る |
| `text_stats` | 文字数・行数・語の頻度を数える |

- 失敗は `isError: true` で返します。返りの字面ではなく型で失敗を分けています（[fio-typed-failure](https://github.com/su-mi-ka/fio-typed-failure) と同じ物を同梱）。
- `hash_file` 以外は何も読み書きしません。

## 起動

```
pip install .
fio-dev-utils-mcp          # stdio の MCP サーバー
```

MCP クライアントの設定例は `mcp.example.json` にあります。

## テスト

```
pip install -e .[dev]
pytest
```

## License

MIT
