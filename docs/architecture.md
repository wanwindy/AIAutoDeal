# AIAutoDeal Platform Architecture

## Vision
Build an extensible, production-ready platform that executes and evaluates AI trading agents on real or paper brokerage accounts. The system mirrors nof1.ai's Alpha Arena by combining:
- **Live execution** across equities brokers with strict risk controls.
- **Unified APIs** for market data, order routing, monitoring, and compliance.
- **Real-time observability** through dashboards and leaderboards.
- **End-to-end auditability** covering signal creation to order fills.

The platform targets phased delivery: **P0** (paper trading MVP), **P1** (multi-model arena with rich risk control), **P2** (multi-broker, compliance-ready, third-party model onboarding).

## Layered Architecture

```
┌───────────────────────────────────────────────────────────────────────┐
│ Frontend (Next.js)                                                     │
│  • Live portfolio + risk dashboard                                     │
│  • Leaderboards, model cards, ModelChat                                │
└──────────────┬────────────────────────────────────────────────────────┘
               │ WebSocket/SSE + REST
┌──────────────▼────────────────────────────────────────────────────────┐
│ API Gateway (FastAPI)                                                 │
│  • AuthN/Z, KYC, API key mgmt                                         │
│  • Intent endpoints (place_order, risk updates, metrics)              │
│  • GraphQL/REST for analytics                                         │
└──────────────┬────────────┬───────────────────────────────────────────┘
               │            │
┌──────────────▼───────┐ ┌──▼──────────────────────────────────────────┐
│ Execution Orchestrator│ │ Monitoring & Analytics                      │
│  • Intent-to-order    │ │  • Metrics fan-out (Kafka→ClickHouse)       │
│  • Order state machine│ │  • Alerting (Prometheus/Grafana)            │
│  • Risk gatekeepers   │ │  • Leaderboard jobs                         │
└──────────────┬────────┘ └──┬─────────────────────────────────────────┘
               │             │
┌──────────────▼────────┐ ┌──▼──────────────────────────────────────────┐
│ Broker/Data Adapters  │ │ Data Platform                               │
│  • Alpaca, IBKR, ...  │ │  • Lakehouse (S3 + Delta/Parquet)           │
│  • Polygon, custom MD │ │  • OLAP (ClickHouse)                        │
└──────────────┬────────┘ │  • OLTP (Postgres/Timescale)                │
               │          └──┬──────────────────────────────────────────┘
┌──────────────▼────────┐    │
│ Strategy & Agent Layer│    │
│  • Feature pipeline   │    │
│  • Signal engines     │    │
│  • LLM agent MCP tools│    │
└───────────────────────┘    │
                             ▼
                        Observability Bus (Kafka)
```

## Core Services

### 1. Data Ingestion Service
- Connectors for Polygon.io (equities, news), with adapters for CSV/backfill.
- Normalizes ticks/bars/news into unified schemas.
- Publishes to Kafka topics (`market.bars`, `market.quotes`, `market.news`).
- Handles backfill ingestion into object storage (Parquet) and ClickHouse.

### 2. Strategy Runtime
- Modular pipeline: data → features → signal.
- Supports hybrid strategies:
  - Classical factor/CTA signals (vectorbt/backtesting integration).
  - ML/DL models (PyTorch/LightGBM).
  - LLM agent orchestrating research (via MCP tools) without direct order writes.
- Emits `SignalIntent` events persisted in Postgres and Kafka.

### 3. Risk Engine
- Evaluates intents against account/model limits (max leverage, drawdown, per-order VaR).
- Maintains rolling metrics (PnL, exposure, concentration).
- Produces `RiskDecision` artifacts stored for audit.
- Interacts with compliance rules (trading hours, circuit breakers).

### 4. Execution Orchestrator
- Converts approved intents into executable orders (supports iceberg/slicing).
- Routes to broker adapters based on cost/latency/availability.
- Tracks order states (New→Pending→Filled/Partial→Cancelled/Rejected).
- Handles retries, rejects, and reconciliation with broker reports.

### 5. Broker & Market Adapters
- **Broker**: Alpaca (paper/live), Interactive Brokers (TWS/Gateway), placeholders for Tiger/BrokerUP.
- **Market Data**: Polygon WebSocket, fallback to broker-provided streams.
- Normalize responses, surface heartbeats and error telemetry.

### 6. Monitoring & Leaderboard
- Real-time metrics aggregator updates equity curves, Sharpe, drawdown, win rate.
- Leaderboard service ranks models over 72h and full history windows.
- ModelCard generator composes metadata (strategy, risk disclosures, dataset provenance).
- ModelChat service renders trade narratives by reading `SignalIntent`, `RiskDecision`, and fills.

### 7. Compliance & Admin Portal
- User onboarding (KYC/AML integration), secrets management (Vault), audit log viewer.
- Role-based access control for API keys, execution policies, manual overrides.

## Data Stores
- **Postgres**: accounts, positions, orders, signals, risk decisions, audit logs.
- **ClickHouse**: time-series metrics, tick-level analytics, leaderboard snapshots.
- **S3-compatible object storage**: raw market data, research artifacts, model checkpoints.
- **Kafka**: backbone for event streaming (market data, signals, orders, metrics).

## MCP / Tooling Interfaces
- Expose controlled tool endpoints for LLM agents:
  - `get_quote(symbol)`, `get_news(symbol, window)`
  - `request_backtest(config_id)`
  - `submit_intent(symbol, side, qty_target, max_slippage_bps)`
  - `get_risk_limits(account_id)`
- Enforce guardrails so that agents submit intents only; Risk Engine is the single ordering authority.

## Deployment & Operations
- Kubernetes for service orchestration.
- Argo Workflows for backtests/research batch jobs.
- CI/CD with GitHub Actions (lint/test/build/deploy).
- Observability: Prometheus scraping service metrics, Grafana dashboards, Alertmanager.
- Secrets/config via HashiCorp Vault and SOPS-encrypted manifests.

## Security & Compliance Considerations
- Per-model sub-accounting with configurable limits (paper/live).
- Immutable audit trail: append-only logs and event sourcing.
- SOC2-ready practices (least privilege, key rotation, encrypted transport/storage).
- Manual kill-switch and circuit breaker hooks.

## Phased Delivery

### Phase 0 (Weeks 1-3)
- Implement Alpaca paper trading adapter.
- Build FastAPI gateway with auth + intent endpoints.
- Strategy runtime running momentum demo strategy with feature pipeline.
- Real-time dashboard streaming equity/PnL via WebSocket.
- Basic audit logging and order lifecycle tracking.

### Phase 1 (Weeks 4-8)
- Add risk engine with configurable limits, order state machine hardening.
- Introduce leaderboard, model cards, ModelChat narratives.
- Integrate backtest engine sharing execution code path (vectorbt).
- Expand monitoring (Grafana dashboards, Prometheus alerts).

### Phase 2 (Weeks 9-16)
- Add IBKR adapter and multi-account routing.
- Implement third-party model onboarding sandbox.
- Full compliance portal, KYC integration, encryption at rest.
- Live trading pilot with small capital, multi-model competitions.

## Open Questions
- Jurisdictional scope (US-only, HK/China users via offshore brokers?).
- Data licensing and redistribution for frontend analytics.
- Latency vs. cost trade-offs (managed Kafka/ClickHouse vs. self-hosted).
- Governance for model submissions (human review? automated tests?).

