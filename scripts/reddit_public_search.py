#!/usr/bin/env python3
"""Readonly Reddit public search helper for pain-point research.

Uses Reddit's public JSON endpoints with a custom User-Agent.
No credentials required.

Examples:
  source venv/bin/activate
  python scripts/reddit_public_search.py search \
    --subreddit freelance \
    --query "invoice payment client late" \
    --sort top --time year --limit 10 --format jsonl

  python scripts/reddit_public_search.py search \
    --query "site:reddit freelancer late payment" \
    --limit 10 --format json

  python scripts/reddit_public_search.py comments \
    --post-url https://www.reddit.com/r/freelance/comments/njydsa/client_wastes_time_in_meetings_never_replies_to/ \
    --limit 20 --format jsonl
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import requests

USER_AGENT = "hermes-agent-reddit-research/0.1"
BASE_URL = "https://www.reddit.com"
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": USER_AGENT})


def _request_json(url: str, params: dict[str, Any]) -> Any:
    response = SESSION.get(url, params=params, timeout=30)
    response.raise_for_status()
    return response.json()


def _post_record(child: dict[str, Any]) -> dict[str, Any]:
    data = child.get("data", {})
    return {
        "id": data.get("id"),
        "name": data.get("name"),
        "subreddit": data.get("subreddit"),
        "title": data.get("title"),
        "selftext": data.get("selftext"),
        "author": data.get("author"),
        "score": data.get("score"),
        "num_comments": data.get("num_comments"),
        "created_utc": data.get("created_utc"),
        "url": data.get("url"),
        "permalink": f"{BASE_URL}{data.get('permalink', '')}" if data.get("permalink") else None,
        "domain": data.get("domain"),
        "link_flair_text": data.get("link_flair_text"),
        "is_self": data.get("is_self"),
        "over_18": data.get("over_18"),
    }


def search_posts(
    query: str,
    subreddits: list[str],
    sort: str,
    time_filter: str,
    limit: int,
    sleep_seconds: float,
) -> list[dict[str, Any]]:
    targets = subreddits or [None]
    results: list[dict[str, Any]] = []

    for idx, subreddit in enumerate(targets):
        url = f"{BASE_URL}/r/{subreddit}/search.json" if subreddit else f"{BASE_URL}/search.json"
        params = {
            "q": query,
            "sort": sort,
            "t": time_filter,
            "limit": limit,
            "raw_json": 1,
            "type": "link",
        }
        if subreddit:
            params["restrict_sr"] = "on"

        payload = _request_json(url, params)
        children = payload.get("data", {}).get("children", [])
        for child in children:
            record = _post_record(child)
            record["query"] = query
            record["source_subreddit"] = subreddit
            results.append(record)

        if sleep_seconds > 0 and idx < len(targets) - 1:
            time.sleep(sleep_seconds)

    return results


def _normalize_post_path(post_url: str) -> str:
    parsed = urlparse(post_url)
    if parsed.netloc and "reddit.com" not in parsed.netloc:
        raise ValueError(f"Unsupported domain for Reddit post URL: {parsed.netloc}")
    path = parsed.path or post_url
    if not path.endswith(".json"):
        path = path.rstrip("/") + "/.json"
    return path


def _flatten_comment(comment: dict[str, Any], out: list[dict[str, Any]], depth: int = 0) -> None:
    kind = comment.get("kind")
    if kind != "t1":
        return

    data = comment.get("data", {})
    out.append(
        {
            "id": data.get("id"),
            "name": data.get("name"),
            "author": data.get("author"),
            "body": data.get("body"),
            "score": data.get("score"),
            "created_utc": data.get("created_utc"),
            "parent_id": data.get("parent_id"),
            "permalink": f"{BASE_URL}{data.get('permalink', '')}" if data.get("permalink") else None,
            "depth": depth,
        }
    )

    replies = data.get("replies")
    if isinstance(replies, dict):
        for child in replies.get("data", {}).get("children", []):
            _flatten_comment(child, out, depth + 1)


def fetch_comments(post_url: str, sort: str, limit: int) -> dict[str, Any]:
    path = _normalize_post_path(post_url)
    payload = _request_json(f"{BASE_URL}{path}", {"raw_json": 1, "sort": sort, "limit": limit})
    if not isinstance(payload, list) or len(payload) < 2:
        raise RuntimeError("Unexpected Reddit comments payload format")

    post_children = payload[0].get("data", {}).get("children", [])
    comment_children = payload[1].get("data", {}).get("children", [])
    post = _post_record(post_children[0]) if post_children else None

    comments: list[dict[str, Any]] = []
    for child in comment_children:
        _flatten_comment(child, comments, depth=0)

    return {"post": post, "comments": comments}


def _write_output(data: Any, fmt: str, output: str | None) -> None:
    if fmt == "json":
        text = json.dumps(data, ensure_ascii=False, indent=2)
    elif fmt == "jsonl":
        if isinstance(data, dict):
            if "comments" in data and isinstance(data["comments"], list):
                rows = []
                if data.get("post"):
                    rows.append({"record_type": "post", **data["post"]})
                rows.extend({"record_type": "comment", **row} for row in data["comments"])
            else:
                rows = [data]
        elif isinstance(data, list):
            rows = data
        else:
            rows = [data]
        text = "\n".join(json.dumps(row, ensure_ascii=False) for row in rows)
    else:
        raise ValueError(f"Unsupported format: {fmt}")

    if output:
        Path(output).write_text(text + ("\n" if text and not text.endswith("\n") else ""), encoding="utf-8")
    else:
        print(text)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Readonly Reddit public search helper")
    subparsers = parser.add_subparsers(dest="command", required=True)

    search_parser = subparsers.add_parser("search", help="Search public Reddit posts")
    search_parser.add_argument("--query", required=True, help="Search query")
    search_parser.add_argument(
        "--subreddit",
        action="append",
        dest="subreddits",
        default=[],
        help="Restrict to subreddit; repeat flag for multiple subreddits",
    )
    search_parser.add_argument("--sort", choices=["relevance", "hot", "top", "new", "comments"], default="new")
    search_parser.add_argument("--time", choices=["hour", "day", "week", "month", "year", "all"], default="year")
    search_parser.add_argument("--limit", type=int, default=25)
    search_parser.add_argument("--sleep", type=float, default=0.0, help="Seconds to sleep between subreddit requests")
    search_parser.add_argument("--format", choices=["json", "jsonl"], default="json")
    search_parser.add_argument("--output", help="Optional output file path")

    comments_parser = subparsers.add_parser("comments", help="Fetch comments for a Reddit post URL")
    comments_parser.add_argument("--post-url", required=True, help="Full Reddit post URL or permalink")
    comments_parser.add_argument("--sort", choices=["confidence", "top", "new", "controversial", "old", "qa"], default="top")
    comments_parser.add_argument("--limit", type=int, default=50)
    comments_parser.add_argument("--format", choices=["json", "jsonl"], default="json")
    comments_parser.add_argument("--output", help="Optional output file path")

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    try:
        if args.command == "search":
            data = search_posts(
                query=args.query,
                subreddits=args.subreddits,
                sort=args.sort,
                time_filter=args.time,
                limit=args.limit,
                sleep_seconds=args.sleep,
            )
        elif args.command == "comments":
            data = fetch_comments(post_url=args.post_url, sort=args.sort, limit=args.limit)
        else:
            parser.error(f"Unsupported command: {args.command}")
            return 2

        _write_output(data, fmt=args.format, output=args.output)
        return 0
    except requests.HTTPError as exc:
        print(f"HTTP error: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001 - simple CLI script
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
