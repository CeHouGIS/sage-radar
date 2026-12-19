# SAGE RADAR

**Spatial Intelligence Research Observatory** — a self-hosted research workspace for tracking papers, organizing a personal library, and managing a long-term spatial intelligence research plan.

The first release is a working, single-user MVP. It uses a real arXiv Atom API feed and a local SQLite database. The dashboard starts with an empty paper library; it never fills the interface with invented papers or statistics.

The public GitHub Pages site is a static preview of the interface. It can edit the research plan and hypotheses in browser-local storage. Live paper synchronization and the shared SQLite library require the self-hosted backend described below.

## What works

- A responsive Chinese-first dashboard with a research vision, three research pillars, a five-phase roadmap, and eight editable scientific hypotheses.
- Manual arXiv synchronization for recent papers about spatial intelligence, spatial reasoning, interpretability, embodied intelligence, world models, and geospatial AI.
- Venue Radar for IEEE journals, selected computer science A class conferences, Nature and its relevant subjournals, Science family journals, and PNAS. A selected venue can be queried through Crossref's public REST API, with DOI links, author/date metadata, abstract availability, and a local reading-priority score.
- Deduplication by arXiv identifier, source links, PDF links, abstracts, authors, dates, categories, and DOI when supplied by arXiv.
- Search, favorite and read-state controls backed by SQLite. Export the paper catalogue as JSON.
- A local keyword-based reading-priority score. Its configurable dimension weights affect newly synchronized papers. This is a reading aid, not an assessment of paper quality.
- A daily research brief based on collected titles and abstracts. It is labelled as metadata/abstract-based; the app does not invent full-text findings or claim AI analysis.
- Editable roadmap and hypothesis records, saved in SQLite. User-added idea and watch lists are stored in the current browser.
- A daily synchronization scheduler, enabled by default at 08:30 in the server's configured timezone. The server must be running at that time.
- Job logs for successful and failed synchronization attempts.

## Run locally

Requires Python 3.10+ and network access to arXiv. There are no third-party Python packages.

```bash
python app/server.py
```

Open [http://localhost:8000](http://localhost:8000). The database is created at `data/observatory.sqlite3` by default. Set `SAGE_RADAR_DB` to move it. Use **同步最新论文** to fetch the first real paper records.

For local development, configure variables in your shell (for example, `PORT=8080 python app/server.py`). `.env` values are consumed by Docker Compose; the Python server does not parse `.env` files.

## Run with Docker Compose

```bash
docker compose up --build -d
```

The web app is available on port 8000. `./data` is mounted persistently. Set `PORT` or `TZ` in `.env` to change the host port or scheduler timezone. The daily job defaults to 08:30 Asia/Shanghai. Back up the SQLite file while the service is stopped, or use SQLite's online backup API.

## Tests

```bash
python -m unittest discover -s tests -v
```

The tests use temporary SQLite databases and local HTTP requests; they do not call arXiv.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/dashboard` | Database-backed summary and research plan |
| GET | `/api/papers?q=&status=&favorite=` | Search and filter collected papers |
| POST | `/api/sync` | Fetch recent arXiv records |
| GET | `/api/venues` | Read the curated venue registry and coverage groups |
| GET | `/api/venue-papers?venue=nature-mi&year_from=2024` | Fetch recent metadata for one venue from Crossref |
| PATCH | `/api/papers/{arxiv-id}` | Update favorite/read state or note |
| GET / PUT | `/api/roadmap` | Read or replace roadmap phases |
| GET / PUT | `/api/hypotheses` | Read or replace hypotheses |
| GET / PUT | `/api/settings` | Read or replace local settings |
| GET | `/api/brief` | Abstract-based daily brief input |
| GET | `/api/jobs` | Recent scheduler and synchronization logs |
| GET | `/api/export` | Download the paper catalogue as JSON |

## Data and research integrity

- arXiv provides the preprint feed and does not establish peer-review or acceptance status. Crossref provides DOI and venue metadata for Venue Radar.
- Venue Radar uses Crossref for DOI metadata. Crossref indexing is publisher dependent; missing abstracts are shown as missing, and conference container matching can require manual review.
- The server retains the original arXiv abstract and links. The brief is derived from stored metadata and abstracts; full-text analysis and AI analysis are not implemented.
- The heuristic score helps sort personal reading. Its configured weights apply to future fetches and do not describe academic impact.
- Trend counts describe the locally collected sample only, never overall field growth.
- Hypotheses remain unverified until the researcher updates them. User-created research gaps are prompts to investigate, not novelty claims.
- No API keys are needed or embedded in frontend code. No AI vendor is contacted.

## Current scope

This version is a local, single-user application. OpenAlex, Crossref, OpenReview and publisher feeds; authentication; PDF parsing; semantic retrieval/RAG; AI analysis; email notifications; multi-user collaboration; and publication deadline integrations are not connected yet. The interface identifies these as planned or manually maintained areas.

## License

MIT
