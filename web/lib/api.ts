export type Account = {
  id: string
  name: string
  broker: string
  buying_power: number
  equity: number
  is_live: boolean
}

export type Position = {
  symbol: string
  quantity: number
  average_price: number
  unrealized_pnl: number
}

export type Order = {
  id: string
  model_id: string
  symbol: string
  side: string
  quantity: number
  status: string
  created_at: string
}

export type Price = {
  symbol: string
  price: number | null
}

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || 'http://localhost:8080'

async function getJSON<T>(url: string): Promise<T> {
  const res = await fetch(url, { cache: 'no-store' })
  if (!res.ok) {
    throw new Error(`${res.status} ${res.statusText}`)
  }
  return res.json() as Promise<T>
}

export async function getAccounts(): Promise<Account[]> {
  return getJSON<Account[]>(`${API_BASE}/accounts`)
}

export async function getPositions(accountId: string): Promise<Position[]> {
  return getJSON<Position[]>(`${API_BASE}/accounts/${accountId}/positions`)
}

export async function getOrders(accountId: string): Promise<Order[]> {
  return getJSON<Order[]>(`${API_BASE}/accounts/${accountId}/orders`)
}

export async function getPrice(symbol: string): Promise<Price> {
  // Normalize BTC/USD to BTC/USDT for crypto fallback
  const norm = symbol.includes('/') ? symbol : symbol.replace('USD', 'USDT')
  const url = new URL(`${API_BASE}/market/price`)
  url.searchParams.set('symbol', norm)
  return getJSON<Price>(url.toString())
}

export type EquityPoint = { ts: number; value: number }

export async function computeAccountValue(
  account: Account,
  positions: Position[]
): Promise<{ total: number; priced: Record<string, number> }> {
  // Naive estimate: buying_power + sum(qty * latest_price) ignoring sign conventions
  // If price missing, ignore that symbol
  const priced: Record<string, number> = {}
  for (const p of positions) {
    try {
      const { price } = await getPrice(p.symbol)
      if (price != null) {
        priced[p.symbol] = p.quantity * price
      }
    } catch {
      // ignore
    }
  }
  const posValue = Object.values(priced).reduce((a, b) => a + b, 0)
  const total = (account.buying_power || 0) + posValue
  return { total, priced }
}

export function fmt(n?: number | null, digits = 2) {
  if (n == null || Number.isNaN(n)) return '-'
  return n.toLocaleString(undefined, { maximumFractionDigits: digits })
}

