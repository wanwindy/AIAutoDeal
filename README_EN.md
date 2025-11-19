# AIAutoDeal (English)

> Looking for Chinese instructions? Read [README.md](README.md).

AIAutoDeal is a lightweight trading arena prototype inspired by nof1.ai / Alpha Arena. It provides a minimal-yet-extensible pipeline from data → strategy intent → risk checks → order execution → monitoring, with developer experience and observability in mind.

## Highlights
- **Modular services**: decoupled `adapters`, `risk`, `execution`, `monitoring`, `web`, etc. You can swap in real brokers, live market data, or custom analytics.
- **Unified event stream**: Kafka-style bus (with logging fallback) broadcasting signals/orders/metrics; easy to upgrade to a real Kafka cluster.
- **Risk & audit**: position concentration, leverage, intent TTL, and AI trader logs are persisted for replay/forensics.
- **Next.js dashboard**: `/metrics/leaderboard`, `/metrics/series`, `/ai/logs` power LIVE / Leaderboard / ModelChat views with either real or mock data.
- **Dev automation**: `scripts/dev_up.py` orchestrates docker (Postgres), bootstrap scripts, FastAPI, and Next.js across Windows/macOS/Linux.

## Layout
```
aiautodeal/
  adapters/, agent/, api/, db/, events/, execution/, monitoring/, risk/, strategy/
docs/
  README.md (doc index)  |  architecture.md
  guides/  (project_brief, quick_setup, startup_guide_zh, startup_okx_dashscope, rag_agent_product)
  integration/  (okx_ip_whitelist_guide)
scripts/
  dev_up.py, run_api.py, seed_* , test_*
web/
  README.md, app/, components/, lib/
```

## Quick Start
### 1. Install dependencies
```bash
poetry install
cp .env.example .env   # fill DB / AI / broker credentials
cd web && npm install
```

### 2. Launch
- **Recommended**: `poetry run python scripts/dev_up.py`
  - brings up docker Postgres → bootstraps tables + demo data → starts FastAPI (`http://localhost:8080`) & Next.js (`http://localhost:3000`).
- **Manual route**:
  1. `poetry run python scripts/bootstrap_db.py`
  2. `poetry run python scripts/seed_sample_trades.py && scripts/seed_sample_ai_logs.py`
  3. `poetry run python scripts/run_api.py`
  4. `cd web && npm run dev`

### 3. Smoke test
```bash
curl http://localhost:8080/healthz
curl http://localhost:8080/metrics/leaderboard
curl http://localhost:8080/ai/logs?limit=5
```
Open `http://localhost:3000` for the LIVE dashboard. Configure `web/.env.local` with `NEXT_PUBLIC_API_BASE=http://localhost:8080` if you need cross-origin requests.

## Documentation
| Path | Topic | Notes |
|------|-------|-------|
| `docs/README.md` | Documentation index | Reading order & use cases |
| `docs/architecture.md` | Architecture & roadmap | Service breakdown, event flow |
| `docs/guides/project_brief.md` | Vision / benchmarking | Alpha Arena analysis |
| `docs/guides/quick_setup.md` | Quick setup | 5‑minute onboarding & troubleshooting |
| `docs/guides/startup_guide_zh.md` | Deep dive (CN) | API/DB/script collaboration |
| `docs/guides/startup_okx_dashscope.md` | Practical example | OKX + DashScope integration |
| `docs/guides/rag_agent_product.md` | Product ideas | RAG + Agent roadmap & compliance |
| `docs/integration/okx_ip_whitelist_guide.md` | Integration | OKX IP whitelist / external access |

## Utilities
| Script | Purpose |
|--------|---------|
| `scripts/dev_up.py` | End-to-end bring-up (docker + FastAPI + Next.js) |
| `scripts/run_api.py` | Run FastAPI only (`--host/--port` supported) |
| `scripts/bootstrap_db.py` | Create DB & tables |
| `scripts/seed_sample_*.py` | Seed demo accounts / trades / AI logs |
| `scripts/test_ccxt_connection.py` | Validate CCXT exchange connectivity |

## Roadmap
1. **Real broker connectivity** (Alpaca, IBKR, Binance, OKX) with async fills, reconciliation, risk policies.
2. **AI trader upgrades**: richer personas, RAG tooling, evaluation dashboards, replays, compliance.
3. **Engineering hardening**: pytest + ruff + mypy + GitHub Actions, containerized deploy templates.
4. **Observability**: Prometheus/Grafana, webhook alerts, event replay tooling.

Contributions are welcome via Issues/PRs. Feel free to fork and tailor your own AI trading arena by following `docs/guides/*`.
