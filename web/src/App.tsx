import { useEffect, useMemo, useState } from "react";
import { BriefCard, VideoCard } from "./components/Cards";
import { Drawer } from "./components/Drawer";
import { feedPath, money, signedPct } from "./format";
import type { DataMode, FeedResponse, Lane, NewsBrief } from "./types";

const LANES: { id: Lane; label: string }[] = [
  { id: "for-you", label: "For you" },
  { id: "stocks", label: "Stocks" },
  { id: "commodities", label: "Commodities" },
  { id: "crypto", label: "Crypto" },
  { id: "videos", label: "Videos" },
  { id: "saved", label: "Saved" },
];

function loadSet(key: string): Record<string, boolean> {
  try {
    return JSON.parse(localStorage.getItem(key) || "{}") as Record<string, boolean>;
  } catch {
    return {};
  }
}

export function App() {
  const [mode, setMode] = useState<DataMode>(
    import.meta.env.VITE_DATA === "static" ? "sample" : "live",
  );
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [lane, setLane] = useState<Lane>("for-you");
  const [query, setQuery] = useState("");
  const [watchOnly, setWatchOnly] = useState(false);
  const [symbol, setSymbol] = useState<string | null>(null);
  const [feed, setFeed] = useState<FeedResponse | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [saved, setSaved] = useState<Record<string, boolean>>(() => loadSet("brevity-saved"));
  const [notes, setNotes] = useState<Record<string, string>>(() => {
    try {
      return JSON.parse(localStorage.getItem("brevity-notes") || "{}") as Record<string, string>;
    } catch {
      return {};
    }
  });
  const [editing, setEditing] = useState<string | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);
  const [drawer, setDrawer] = useState<{ symbol: string; briefId: string } | null>(null);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  useEffect(() => {
    localStorage.setItem("brevity-saved", JSON.stringify(saved));
  }, [saved]);

  useEffect(() => {
    localStorage.setItem("brevity-notes", JSON.stringify(notes));
  }, [notes]);

  useEffect(() => {
    let cancel = false;
    setLoading(true);
    setError("");
    fetch(feedPath(mode))
      .then(async (response) => {
        if (!response.ok) throw new Error(`Feed failed (${response.status})`);
        return response.json() as Promise<FeedResponse>;
      })
      .then((payload) => {
        if (!cancel) setFeed(payload);
      })
      .catch((reason: Error) => {
        if (!cancel) {
          setError(
            import.meta.env.VITE_DATA === "static"
              ? "API Live is not hosted on GitHub Pages. Sample data is the published feed."
              : `${reason.message}. Start the API on port 8000, or switch to sample data.`,
          );
        }
      })
      .finally(() => {
        if (!cancel) setLoading(false);
      });
    return () => {
      cancel = true;
    };
  }, [mode]);

  const watchSymbols = useMemo(() => new Set((feed?.quotes ?? []).map((quote) => quote.symbol)), [feed]);

  const visible = useMemo(() => {
    const briefs = feed?.briefs ?? [];
    const needle = query.trim().toLowerCase();
    return briefs.filter((brief) => {
      if (lane === "saved" && !saved[brief.id]) return false;
      if (lane === "videos" && brief.kind !== "video") return false;
      if (lane === "stocks" && brief.lane !== "equities") return false;
      if (lane === "commodities" && brief.lane !== "commodities") return false;
      if (lane === "crypto" && brief.lane !== "crypto") return false;
      if (symbol && !brief.tickers.some((ticker) => ticker.symbol === symbol)) return false;
      if (watchOnly && !brief.tickers.some((ticker) => watchSymbols.has(ticker.symbol))) return false;
      if (!needle) return true;
      const blob = `${brief.headline} ${brief.body} ${brief.catalyst ?? ""} ${brief.tickers
        .map((ticker) => ticker.symbol)
        .join(" ")}`.toLowerCase();
      return blob.includes(needle);
    });
  }, [feed, lane, query, saved, symbol, watchOnly, watchSymbols]);

  const savedCount = Object.values(saved).filter(Boolean).length;
  const drawerBrief = feed?.briefs.find((brief) => brief.id === drawer?.briefId);

  const openTechnicals = (brief: NewsBrief, nextSymbol: string) => {
    setDrawer({ symbol: nextSymbol, briefId: brief.id });
  };

  return (
    <div className={drawer ? "app dimmed" : "app"}>
      <header className="top">
        <div className="brand">
          <span className="mark">B</span>
          <div>
            <strong>Brevity</strong>
            <p>India-first · Equities, commodities and crypto</p>
          </div>
        </div>
        <div className="mode-switch" role="group" aria-label="Data mode">
          <button className={mode === "sample" ? "on" : ""} onClick={() => setMode("sample")}>
            Sample data
          </button>
          <button className={mode === "live" ? "on live" : ""} onClick={() => setMode("live")}>
            API Live
          </button>
        </div>
        <label className="search">
          <span className="sr">Search</span>
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search tickers, news, catalysts"
          />
        </label>
        <div className="top-actions">
          <button className={watchOnly ? "on" : ""} onClick={() => setWatchOnly((value) => !value)}>
            Watchlist only
          </button>
          <button
            onClick={() => {
              setWatchOnly(true);
              setLane("for-you");
              setSymbol(null);
            }}
          >
            Watchlist
          </button>
          <button aria-label="Toggle theme" onClick={() => setTheme((value) => (value === "dark" ? "light" : "dark"))}>
            {theme === "dark" ? "Light" : "Dark"}
          </button>
        </div>
      </header>

      <div className="watch-row">
        <button className={symbol ? "" : "on"} onClick={() => setSymbol(null)}>
          All watchlist
        </button>
        {(feed?.quotes ?? []).map((quote) => (
          <button
            key={quote.symbol}
            className={symbol === quote.symbol ? "on" : ""}
            onClick={() => setSymbol(quote.symbol === symbol ? null : quote.symbol)}
          >
            <span>{quote.symbol}</span>
            {quote.last != null && <strong>{money(quote.currency, quote.last)}</strong>}
            {quote.changePct != null && (
              <em className={quote.changePct < 0 ? "neg" : "pos"}>{signedPct(quote.changePct)}</em>
            )}
          </button>
        ))}
      </div>

      <nav className="lanes">
        {LANES.map((item) => (
          <button key={item.id} className={lane === item.id ? "on" : ""} onClick={() => setLane(item.id)}>
            {item.label}
            {item.id === "saved" ? ` ${savedCount}` : ""}
          </button>
        ))}
      </nav>

      <main>
        <p className="count">
          {loading ? "Fetching wires and quotes…" : `Showing ${visible.length} briefs`}
          {feed?.mode === "live" && feed.fetchedAt ? ` · ${feed.sources.filter((source) => source.ok).length} sources live` : ""}
        </p>
        {error && <p className="banner">{error}</p>}
        {feed?.quoteErrors?.length ? (
          <p className="banner">
            Quote feed missed {feed.quoteErrors.map((item) => item.symbol).join(", ")}.
          </p>
        ) : null}
        <div className="column">
          {visible.map((brief) =>
            brief.kind === "video" ? (
              <VideoCard
                key={brief.id}
                brief={brief}
                saved={Boolean(saved[brief.id])}
                onSave={() => setSaved((current) => ({ ...current, [brief.id]: !current[brief.id] }))}
              />
            ) : (
              <BriefCard
                key={brief.id}
                brief={brief}
                note={notes[brief.id] ?? brief.traderNote}
                editing={editing === brief.id}
                open={openId === brief.id}
                saved={Boolean(saved[brief.id])}
                onNote={(value) => setNotes((current) => ({ ...current, [brief.id]: value }))}
                onToggleEdit={() => setEditing((current) => (current === brief.id ? null : brief.id))}
                onToggleOpen={() => setOpenId((current) => (current === brief.id ? null : brief.id))}
                onSave={() => setSaved((current) => ({ ...current, [brief.id]: !current[brief.id] }))}
                onTechnicals={(next) => openTechnicals(brief, next)}
              />
            ),
          )}
          {!loading && !error && visible.length === 0 && (
            <p className="banner">Nothing in this lane matches the watchlist or search.</p>
          )}
        </div>
        {feed && (
          <footer className="sources">
            {feed.sources.map((source) => (
              <span key={source.id} className={source.ok === false ? "bad" : ""}>
                {source.name}
                {typeof source.count === "number" ? ` ${source.count}` : ""}
              </span>
            ))}
          </footer>
        )}
      </main>

      {drawer && (
        <Drawer
          symbol={drawer.symbol}
          mode={mode}
          related={drawerBrief?.tickers.map((ticker) => ticker.symbol) ?? [drawer.symbol]}
          catalyst={drawerBrief?.catalyst ?? null}
          onClose={() => setDrawer(null)}
          onSymbol={(next) => setDrawer({ symbol: next, briefId: drawer.briefId })}
        />
      )}
    </div>
  );
}
