# Claude Code Operational Guide — Personal Health Agent

## Context: Personal health agent that connects to Strava and ingests context from Claude Projects

This is a personal side project. The agent pulls activity data from Strava's API and synthesizes context from Claude web sessions (Projects) to build a personalized health intelligence layer.

**These are guidelines with room for judgment.** Use common sense. When in doubt, ask.

---

## ⚡ Quick Start

### Top 3 Rules

1. **Plan before building** — Use plan mode for any task touching >2 files or requiring API design decisions.
2. **Test before shipping** — Write tests first (TDD). Nothing is done until it verifiably works.
3. **Keep it simple** — This is a personal project. Avoid over-engineering. Build what's needed, not what's hypothetically useful.

### Project Goals

- **Strava integration**: Ingest activity data (runs, rides, swims, etc.) via Strava API
- **Claude Projects context**: Pull structured context from Claude web session projects (notes, insights, plans)
- **Health intelligence**: Surface patterns, trends, and recommendations from combined data
- **Agent loop**: Eventually run autonomously on a schedule to summarize, flag anomalies, and suggest actions

### Stack Assumptions (update as decided)

- Python 3.12+
- Strava API v3 (OAuth2)
- Claude API (claude-sonnet-4-6 or claude-haiku-4-5 for cost efficiency)
- Local SQLite or JSON store for now (upgrade to Postgres if needed)
- `uv` for package management

---

## Folder Structure

```
personal-health-agent/
├── CLAUDE.md                  - This file
├── tasks/
│   ├── todo.md                - Current task list
│   └── lessons.md             - Self-improvement log
├── .claude/
│   ├── skills/                - Reusable dev skills
│   └── commands/              - Slash commands
├── src/
│   ├── strava/                - Strava API client, auth, models
│   ├── claude_projects/       - Claude Projects context ingestion
│   ├── agent/                 - Core agent loop, prompts, tools
│   ├── storage/               - Data persistence layer
│   └── analysis/              - Pattern detection, trend analysis
├── tests/                     - Mirrors src/ structure
├── scripts/                   - One-off utilities, data backfill
└── config/                    - API keys, settings (gitignored)
```

---

## Development Workflow

### 1. Plan First
- Use `deep-planning` skill for architecture decisions
- Use `feature-planning-and-decomposition` skill when starting a new feature
- Write plan to `tasks/todo.md` before touching code

### 2. Test-Driven
- Use `test-driven-execution` skill — write failing test first, then make it pass
- Unit tests for all data parsing, transformation, and business logic
- Integration tests for API clients (mock the HTTP layer)

### 3. Build Incrementally
- Start with Strava auth and a single data pull before building analysis
- Start with manual context injection before automating Claude Projects ingestion
- Ship working thin slices, not complete systems

### 4. Capture Lessons
- After any correction or unexpected behavior: update `tasks/lessons.md`
- Record what assumption was wrong and the fix

---

## Strava API Notes

- Base URL: `https://www.strava.com/api/v3/`
- Auth: OAuth2 — authorization code flow, short-lived access tokens + refresh tokens
- Key endpoints to care about:
  - `GET /athlete/activities` — list activities with pagination
  - `GET /activities/{id}` — full detail for a single activity
  - `GET /activities/{id}/streams` — raw time-series data (HR, power, cadence, etc.)
  - `GET /athlete/stats` — totals and PRs
- Rate limits: 100 req/15min, 1000 req/day (free tier)
- Store refresh token securely in `config/` (gitignored)

---

## Claude Projects Context Ingestion

The goal is to bring structured notes/context from Claude.ai Projects into this agent.

**Current approach (manual → automate later):**
- Export key context as markdown files into `src/claude_projects/data/`
- Agent reads these as additional context when building health summaries
- Future: explore Claude API's Projects API if/when available, or scrape via browser automation

**What context is useful:**
- Health goals set in Claude sessions
- Prior analysis summaries
- Workout notes, injury logs, nutrition context
- Any structured data you've built up in web sessions

---

## Agent Loop Design

```
Trigger (cron / manual)
  → Fetch new Strava activities since last run
  → Load Claude Projects context
  → Run analysis (trends, anomalies, goal progress)
  → Generate summary via Claude API
  → Output to: terminal / file / Slack / TBD
```

---

## Core Engineering Principles

### Simplicity First
- No abstractions until needed 3+ times
- No features beyond what's asked
- Personal project = you are the only user; don't over-engineer for scale

### Security
- Never commit API keys, tokens, or credentials
- Keep `config/` in `.gitignore`
- Use environment variables or a local `.env` file

### No Laziness
- Find root causes, not workarounds
- If an API call fails, understand why before retrying
- Delete unused code — no `_unused` renames

---

## Skills Available

| Skill | When to Use |
|-------|-------------|
| `deep-planning` | Architecture decisions, system design |
| `feature-planning-and-decomposition` | Starting a new feature |
| `specification-driven-development` | Complex multi-agent refactors |
| `test-driven-execution` | Any bug fix or new logic |
| `post-implementation-retrospective` | After completing a feature |
| `skill-creator` | Building new reusable skills |
| `ui-design` | If/when a web UI is needed |
| `xlsx` | Data analysis, exporting metrics |

---

## Task Management

**`tasks/todo.md`** — active task list with checkboxes
**`tasks/lessons.md`** — self-improvement log (update after any correction)

---

## When in Doubt

1. Is there a simpler way to do this?
2. Does a test exist for this behavior?
3. Is this in scope for what was asked?
4. Ask.

---

*Personal Health Agent v0.1 — started 2026-02-25*
