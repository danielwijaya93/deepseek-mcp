# deepseek-mcp

MCP server over the DeepSeek Search & Fetch APIs (`POST /v1/tools/search`, `POST /v1/tools/fetch`).

## Tools

- `search(query, count=10, need_content=False, ori_question=None, localization=None)` — ranked web results from the DeepSeek Search API (title, url, snippet, summary, content, site_name, date, authority 0-4, rerank_score). Query operators such as `site:`, `-site:`, `-term`, `"exact phrase"`, `lang:zh,en`, `after:2025`, `before:2025-06-01` are forwarded.
- `fetch(url)` — fetch one web page via the DeepSeek Fetch API; returns `{title, content}` with content as Markdown.

Returns are billed per successful request by DeepSeek ($0.75 / 1,000 for each API). See the [Search & Fetch guide](https://api-docs.deepseek.com/guides/search/).

## Configuration

Requires a DeepSeek API key in the `DEEPSEEK_API_KEY` environment variable. Keep the key out of committed files — pass it through the MCP client's `env` block, e.g. with Quartz (`~/.quartz/mcp.json`), which expands `${VAR}` placeholders:

```json
{
  "mcpServers": {
    "deepseek-search-fetch": {
      "command": "uv",
      "args": ["run", "--project", "/path/to/deepseek-mcp", "deepseek-mcp"],
      "env": {"DEEPSEEK_API_KEY": "${DEEPSEEK_API_KEY}"}
    }
  }
}
```

## Run

```bash
uv run deepseek-mcp
```

Python 3.11+; depends on `mcp>=2`.
