# AIAutoDeal Web (Next.js)

This frontend is adapted from open-nof1.ai and wired to AIAutoDeal FastAPI.

- Framework: Next.js 15 (App Router)
- Styling: Tailwind CSS v4
- Charts: Recharts

## Setup

1) Install deps

```
cd web
npm i
```

2) Configure backend API base

Create `.env.local`:

```
NEXT_PUBLIC_API_BASE=http://localhost:8080
```

3) Run

```
npm run dev
```

Then open http://localhost:3000

## API Integration

- GET `/api/pricing` proxies to `${NEXT_PUBLIC_API_BASE}/market/price` for BTC/ETH/SOL/DOGE/BNB and normalizes to UI shape.
- GET `/api/metrics` aggregates `${NEXT_PUBLIC_API_BASE}/metrics/leaderboard` and `${NEXT_PUBLIC_API_BASE}/metrics/series` and returns data for the dashboard.
- GET `/api/model/chat` aggregates `${NEXT_PUBLIC_API_BASE}/ai/logs` into a simple ModelChat feed.

You can customize these routes under `app/api/` if your backend base or endpoints differ.
