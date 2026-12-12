# CLAUDE.md

NYC Business Launchpad: hackathon app (Claude Build Day NYC, Main Street track). Keep it simple and demoable.

- Backend: `app.py` (FastAPI). `POST /api/plan {idea}` streams NDJSON events: `status`, `sources`, `text`, `error`, `done`.
- Research: Tavily `search` (official domains in `OFFICIAL_DOMAINS`, plus one open-web market query) then `extract` on top official URLs.
- Writing: Anthropic Python SDK, `claude.messages.stream`, model from `CLAUDE_MODEL` env (default `claude-opus-5-5`), effort `low` for demo speed. Thinking can't be disabled on this model; don't add `temperature` or `budget_tokens` (400).
- Chat: `POST /api/chat {idea, plan, sources, history, question}` runs a fresh Tavily search, emits new `sources` (numbered after existing), then streams a cited answer. Shared helper `_claude_stream`.
- Frontend: `static/index.html`, vanilla JS + marked.js from CDN. Citations `[n]` become links to source n.
- Keys live in `.env` (never commit it). Run: `uvicorn app:app --reload`.
- Requirements: must use real Claude API + real Tavily API. Repo must be public.
