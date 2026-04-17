---
name: x-twitter-cli
description: "Use the authenticated twitter CLI as the primary source for X/Twitter tasks in this workspace: reading user timelines, checking what someone posted today, fetching tweet details/replies, searching X, diagnosing auth, and maintaining the local twitter CLI install. Trigger when the user asks about posts on X/Twitter, tweets from @handles, recent activity on X, or when the twitter CLI needs status, repair, or auto-update."
---

# X/Twitter via CLI

Use the local authenticated `twitter` CLI only. Do not start with generic web search, public scraping, feed-based substitution, or any fallback path when the question is specifically about X/Twitter content.

## Quick workflow

1. Run `scripts/ensure-twitter-cli.sh ensure` before X/Twitter work.
   - This checks the installed version.
   - It auto-updates `twitter-cli` when a newer version exists.
   - It reapplies the local search fix after install/check so `twitter search` does not regress on this host.
   - It caches the check for 24h in `state/x-twitter-cli/update-check.json`.
2. Run `twitter status` first.
   - If it returns `authenticated: true`, treat the CLI as live and use it immediately.
   - In this workspace, a common working auth path is cookie-based auth via `~/.config/twitter-cli/env` or `~/.config/twitter-cli/service.env` using `TWITTER_AUTH_TOKEN` + `TWITTER_CT0`.
   - Do not assume the upstream `x-cli` API-key flow is the active path on the machine.
3. Use the CLI command that matches the task.
4. If the needed CLI subcommand fails, report the CLI failure clearly and stop.
5. Say clearly when the answer is from:
   - authored posts only
   - retweets/boosts mixed in
   - incomplete CLI retrieval

## Task map

### Read one user's recent posts
Use:

```bash
scripts/ensure-twitter-cli.sh ensure
twitter user-posts <handle> -n 20 --json
```

Prefer filtering authored posts from retweets in your analysis.

### Check what someone posted today
1. Fetch recent posts with `twitter user-posts <handle> -n 40 --json`.
2. Filter by `author.screenName == <handle>` when you need authored posts only.
3. Compare `createdAt` against the requested day/time window.
4. Separate originals from retweets before summarizing.

### Fetch one tweet and its replies
Use:

```bash
scripts/ensure-twitter-cli.sh ensure
twitter tweet <tweet-id>
```

### Search X/Twitter
Use:

```bash
scripts/ensure-twitter-cli.sh ensure
twitter search "<query>" --json
```

If search is flaky in the current CLI/API path, say so clearly. Do not fall back to feed, web scraping, web search, or other sources.

### Diagnose or maintain the CLI
Use:

```bash
scripts/ensure-twitter-cli.sh status
scripts/ensure-twitter-cli.sh ensure
twitter status
twitter doctor
```

## Guardrails

- Treat the CLI as the workspace primary source for X/Twitter.
- Do not use fallback sources. This skill exists to use the `twitter` CLI only.
- When the CLI returns mixed content, explicitly distinguish:
  - posts by the account
  - retweets/reposts
  - quoted content from other people
- When precision matters, include tweet IDs or timestamps.
- If auth is broken, report that directly instead of bluffing.

## References

- Read `references/commands.md` when you need the command cheat sheet or environment-specific paths.
