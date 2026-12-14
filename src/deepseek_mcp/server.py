#!/usr/bin/env python3
"""MCP server over DeepSeek Search & Fetch API (/v1/tools/search, /v1/tools/fetch)."""
from __future__ import annotations

import ipaddress
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from mcp.server.mcpserver import MCPServer

BASE = "https://api.deepseek.com"
TIMEOUT_S = 30
MAX_ATTEMPTS = 3
RETRY_BASE_DELAY_S = 1.0
MAX_RETRY_AFTER_S = 10.0

mcp = MCPServer(name="deepseek-search-fetch")


def get_key() -> str | None:
    return os.environ.get("DEEPSEEK_API_KEY")


def _error_message(raw: bytes, fallback: str) -> str:
    text = raw.decode("utf-8", errors="replace").strip()
    if text:
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = None
        if isinstance(data, dict):
            err = data.get("error")
            if isinstance(err, dict) and err.get("message"):
                return str(err["message"])
            if isinstance(err, str) and err:
                return err
        return text[:500]
    return fallback


def _retry_delay(attempt: int, headers: Any) -> float:
    raw = headers.get("Retry-After") if headers is not None else None
    if raw:
        try:
            return min(max(float(raw), 0.0), MAX_RETRY_AFTER_S)
        except (TypeError, ValueError):
            pass
    return RETRY_BASE_DELAY_S * (2**attempt)


def _call(path: str, payload: dict[str, Any]) -> dict[str, Any]:
    key = get_key()
    if not key:
        raise ValueError("DEEPSEEK_API_KEY not set (env var or skill .env)")
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
        method="POST",
    )
    for attempt in range(MAX_ATTEMPTS):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            raw = e.read()
            retryable = e.code in (408, 429) or e.code >= 500
            if retryable and attempt + 1 < MAX_ATTEMPTS:
                time.sleep(_retry_delay(attempt, e.headers))
                continue
            message = _error_message(raw, f"HTTP {e.code}")
            raise RuntimeError(f"HTTP {e.code} from DeepSeek: {message}") from e
        except (urllib.error.URLError, TimeoutError) as e:
            raise RuntimeError(f"Network error: {e}") from e
    raise AssertionError("unreachable")


def _clean_query(query: str) -> str:
    text = query.strip() if isinstance(query, str) else ""
    if not text or len(text) > 128:
        raise ValueError("query must contain 1-128 non-whitespace characters")
    return text


def _optional_question(ori_question: str | None) -> str | None:
    if ori_question is None:
        return None
    text = ori_question.strip()
    if not text:
        return None
    if len(text) > 128:
        raise ValueError("ori_question must contain 1-128 characters")
    return text


def _clean_localization(localization: str | None) -> str | None:
    if localization is None:
        return None
    text = localization.strip()
    if not text:
        return None
    try:
        ipaddress.ip_address(text)
    except ValueError as exc:
        raise ValueError(f"localization must be an IP address: {localization!r}") from exc
    return text


def _clean_url(url: str) -> str:
    text = url.strip() if isinstance(url, str) else ""
    if not text or len(text) > 8192:
        raise ValueError("url must contain 1-8192 characters")
    parts = urllib.parse.urlsplit(text)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError("url must be an http or https URL with a host")
    if parts.username is not None or parts.password is not None:
        raise ValueError("url must not contain a username or password")
    return text


@mcp.tool()
def search(
    query: str,
    count: int = 10,
    need_content: bool = False,
    ori_question: str | None = None,
    localization: str | None = None,
) -> list[dict[str, Any]]:
    """Search the web via DeepSeek Search API (ranked results with authority 0-4; 3-4 = highly authoritative).

    count is clamped to 1-50. need_content=True adds page content to each result.
    ori_question is the user's original question (improves query understanding).
    localization is an optional IP address to localize results. Query operators
    are forwarded: site:, -site:, -term, "exact phrase", -"phrase", lang:zh,en,
    after:YYYY[-MM-DD], before:YYYY[-MM-DD].
    """
    payload: dict[str, Any] = {
        "query": _clean_query(query),
        "count": min(max(int(count), 1), 50),
        "need_content": bool(need_content),
    }
    question = _optional_question(ori_question)
    if question is not None:
        payload["ori_question"] = question
    localization_value = _clean_localization(localization)
    if localization_value is not None:
        payload["localization"] = localization_value
    return _call("/v1/tools/search", payload).get("results", [])


@mcp.tool()
def fetch(url: str) -> dict[str, Any]:
    """Fetch one web page via DeepSeek Fetch API; returns {title, content} with content as Markdown."""
    return _call("/v1/tools/fetch", {"url": _clean_url(url)})


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
