export interface MarketState {
  current_price: number;
  current_ema20: number;
  current_macd: number;
  current_rsi: number;
  open_interest: { latest: number; average: number };
  funding_rate: number;
  intraday: { mid_prices: number[]; ema_20: number[]; macd: number[]; rsi_7: number[]; rsi_14: number[] };
  longer_term: {
    ema_20: number;
    ema_50: number;
    atr_3: number;
    atr_14: number;
    current_volume: number;
    average_volume: number;
    macd: number[];
    rsi_14: number[];
  };
}

