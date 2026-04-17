# X/Twitter CLI commands

Use these commands after `scripts/ensure-twitter-cli.sh ensure`.

## Core commands

- `twitter status` — verify authenticated session
- `twitter whoami` — identify logged-in account
- `twitter user steipete` — profile lookup
- `twitter user-posts steipete -n 20 --json` — recent timeline for one account
- `twitter tweet <id>` — single tweet + replies
- `twitter search "your query" --json` — search tweets
- `twitter feed --json` — home timeline

## Output rules

- Prefer `--json` when the result will be parsed.
- Prefer `--full-text` for table/yaml output when long tweets matter.
- For summaries, separate:
  - authored posts
  - retweets/boosts
  - replies
- When a search call fails, report the CLI failure directly. Do not use feed, web search, scraping, or other fallback sources.

## Notes about this environment

- Wrapper bin: `/root/.local/bin/twitter`
- Actual install: `/opt/twitter-cli`
- Auth env file: `/root/.config/twitter-cli/env`
- The CLI is the primary source for X/Twitter lookups in this workspace.
- `scripts/ensure-twitter-cli.sh ensure` also reapplies the local `SearchTimeline` patch after checks/updates on this host.
