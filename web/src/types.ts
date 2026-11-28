export type DataMode = "live" | "sample";
export type Lane = "for-you" | "stocks" | "commodities" | "crypto" | "videos" | "saved";
export type FrameId = "15m" | "1h" | "4h" | "1D";

export interface TickerChip {
  symbol: string;
  venue: string;
  last: number | null;
  changePct: number | null;
  currency: string;
}

export interface Spark {
  rsi: number | null;
  trend: string | null;
  points: { t: string; v: number }[];
}

export interface NewsBrief {
  id: string;
  kind: "brief" | "video";
  lane: string;
  headline: string;
  body: string;
  bodyFull: string;
  wordCount: number;
  wordTarget: string;
  clipped: boolean;
  publishedAt: string | null;
  ageLabel?: string;
  source: { name: string; url: string };
  dedupedOutlets: number;
  tickers: TickerChip[];
  spark: Spark | null;
  catalyst: string | null;
  traderNote: string;
  dataMode: DataMode;
  desk: string;
  video?: {
    duration: string;
    creator: string;
    handle: string;
    watchlistOverlap: string[];
    opinionLabel: string;
    nestedClip: string;
    nestedDuration: string;
    nestedNote: string;
    nestedTag: string;
  };
}

export interface Quote extends TickerChip {
  name: string;
  dataMode: DataMode;
}

export interface SourceStatus {
  id: string;
  name: string;
  lane: string;
  url: string;
  ok?: boolean;
  count?: number;
  error?: string | null;
}

export interface FeedResponse {
  mode: DataMode;
  fetchedAt: string | null;
  sources: SourceStatus[];
  quoteErrors: { symbol: string; error: string }[];
  quotes: Quote[];
  briefs: NewsBrief[];
}

export interface FrameSnapshot {
  rsi14: number | null;
  rsiBand: string | null;
  ema20: number | null;
  ema50: number | null;
  trend: string;
  trendLocation: string;
  points: { t: string; v: number }[];
}

export interface Technicals {
  symbol: string;
  name: string;
  venue: string;
  currency: string;
  dataMode: DataMode;
  delayLabel: string;
  last: number;
  changePct: number | null;
  biasLabel: string;
  contextLabel: string;
  sessionLow: number | null;
  sessionHigh: number | null;
  week52Low: number | null;
  week52High: number | null;
  rvol: number | null;
  openInterest: string | null;
  openInterestChangePct: number | null;
  catalyst: string | null;
  pivots: { s2: number; s1: number; pivot: number; r1: number; r2: number } | null;
  levelsAvailable: boolean;
  technicalReading: string;
  frames: Partial<Record<FrameId, FrameSnapshot>>;
}
