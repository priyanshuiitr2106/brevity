import { useEffect, useState } from "react";
import { money, signedPct, technicalsPath } from "../format";
import type { DataMode, FrameId, Technicals } from "../types";
import { PriceChart } from "./Chart";

const FRAMES: FrameId[] = ["15m", "1h", "4h", "1D"];

function RangeTrack({
  low,
  high,
  mark,
  lowLabel,
  highLabel,
}: {
  low: number;
  high: number;
  mark: number;
  lowLabel: string;
  highLabel: string;
}) {
  const pct = Math.min(100, Math.max(0, ((mark - low) / (high - low)) * 100));
  return (
    <div className="range">
      <div className="range-labels">
        <span>{lowLabel}</span>
        <span>{highLabel}</span>
      </div>
      <div className="range-track">
        <span className="range-mark" style={{ left: `${pct}%` }} />
      </div>
    </div>
  );
}

export function Drawer({
  symbol,
  mode,
  related,
  catalyst,
  onClose,
  onSymbol,
}: {
  symbol: string;
  mode: DataMode;
  related: string[];
  catalyst: string | null;
  onClose: () => void;
  onSymbol: (symbol: string) => void;
}) {
  const [frame, setFrame] = useState<FrameId>("1D");
  const [snapshot, setSnapshot] = useState<Technicals | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancel = false;
    setError("");
    setSnapshot(null);
    fetch(technicalsPath(symbol, mode))
      .then(async (response) => {
        if (!response.ok) throw new Error("No snapshot");
        return response.json() as Promise<Technicals>;
      })
      .then((payload) => {
        if (!cancel) setSnapshot(payload);
      })
      .catch(() => {
        if (!cancel) setError("This symbol has no snapshot in the current data mode.");
      });
    return () => {
      cancel = true;
    };
  }, [symbol, mode]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const active = snapshot?.frames[frame];
  const down = (snapshot?.changePct ?? 0) < 0;
  const pivots = snapshot?.pivots;
  const chartLevels =
    pivots && frame === "1D"
      ? [
          { name: "R1", value: pivots.r1 },
          { name: "P", value: pivots.pivot },
          { name: "S1", value: pivots.s1 },
        ]
      : [];

  return (
    <div className="drawer-root">
      <button className="scrim" aria-label="Close trade technicals" onClick={onClose} />
      <aside className="drawer" role="dialog" aria-label="Trade technicals">
        <header className="drawer-head">
          <div>
            <div className="drawer-title">
              <strong>{symbol}</strong>
              {snapshot && <span className="chip">{snapshot.venue}</span>}
              {snapshot?.dataMode === "sample" && <span className="chip sample">Sample data</span>}
            </div>
            <p className="muted">
              {snapshot ? `${snapshot.name} · ${snapshot.delayLabel}` : "Loading snapshot"}
            </p>
          </div>
          <button className="icon-btn" onClick={onClose} aria-label="Close">
            ×
          </button>
        </header>

        {related.length > 1 && (
          <div className="segment">
            {related.map((item) => (
              <button key={item} className={item === symbol ? "on" : ""} onClick={() => onSymbol(item)}>
                {item}
              </button>
            ))}
          </div>
        )}

        {error && <p className="banner">{error}</p>}

        {snapshot && (
          <>
            <div className="price-row">
              <div>
                <div className="last">{money(snapshot.currency, snapshot.last)}</div>
                <div className={down ? "neg" : "pos"}>{signedPct(snapshot.changePct)}</div>
                <div className="bias">
                  <span>{snapshot.biasLabel}</span>
                  <span className="chip quiet">{snapshot.contextLabel}</span>
                </div>
              </div>
              <div className="segment frames">
                {FRAMES.map((item) => (
                  <button key={item} className={item === frame ? "on" : ""} onClick={() => setFrame(item)}>
                    {item}
                  </button>
                ))}
              </div>
            </div>

            {active ? (
              <PriceChart
                points={active.points}
                levels={chartLevels}
                currency={snapshot.currency}
                down={down}
              />
            ) : (
              <p className="banner">
                {frame} is not in this snapshot. The daily pane is the one this feed fills.
              </p>
            )}

            <div className="reading">
              {frame === "1D" || !active
                ? snapshot.technicalReading
                : `${active.trendLocation}. ${
                    active.rsi14 != null
                      ? `RSI (14) is ${active.rsi14}${
                          active.rsiBand && active.rsiBand !== "Mid-range"
                            ? `, ${active.rsiBand.toLowerCase()}.`
                            : "."
                        }`
                      : ""
                  }`}
            </div>

            {active && (
              <div className="stat-grid">
                <section>
                  <p className="kicker">Trend regime</p>
                  <h3>{active.trend}</h3>
                  <p className="muted">{active.trendLocation}</p>
                  <p className="muted">
                    {active.ema20 != null && `EMA20 ${money(snapshot.currency, active.ema20)}`}
                    {active.ema50 != null && ` · EMA50 ${money(snapshot.currency, active.ema50)}`}
                  </p>
                </section>
                <section>
                  <div className="rsi-head">
                    <p className="kicker">RSI (14)</p>
                    {active.rsiBand && active.rsiBand !== "Mid-range" && (
                      <span className="chip good">{active.rsiBand}</span>
                    )}
                  </div>
                  <h3>{active.rsi14 ?? "—"}</h3>
                  <div className="rsi-track">
                    <span style={{ width: `${Math.min(100, active.rsi14 ?? 0)}%` }} />
                  </div>
                </section>
              </div>
            )}

            {pivots && (
              <section className="pivots">
                <div className="section-label">Classic pivots and reference levels</div>
                <div className="pivot-row">
                  {(
                    [
                      ["S2", pivots.s2],
                      ["S1", pivots.s1],
                      ["Pivot", pivots.pivot],
                      ["R1", pivots.r1],
                      ["R2", pivots.r2],
                    ] as const
                  ).map(([label, value]) => (
                    <div key={label}>
                      <span>{label}</span>
                      <strong>{money(snapshot.currency, value)}</strong>
                    </div>
                  ))}
                </div>
                {snapshot.sessionLow != null && snapshot.sessionHigh != null && (
                  <RangeTrack
                    low={snapshot.sessionLow}
                    high={snapshot.sessionHigh}
                    mark={snapshot.last}
                    lowLabel={`Session low ${money(snapshot.currency, snapshot.sessionLow)}`}
                    highLabel={`Session high ${money(snapshot.currency, snapshot.sessionHigh)}`}
                  />
                )}
                {snapshot.week52Low != null && snapshot.week52High != null && (
                  <RangeTrack
                    low={snapshot.week52Low}
                    high={snapshot.week52High}
                    mark={snapshot.last}
                    lowLabel={`52W low ${money(snapshot.currency, snapshot.week52Low)}`}
                    highLabel={`52W high ${money(snapshot.currency, snapshot.week52High)}`}
                  />
                )}
              </section>
            )}

            <div className="metric-row">
              <section>
                <p className="kicker">RVOL</p>
                <strong>{snapshot.rvol != null ? `${snapshot.rvol.toFixed(2)}x` : "—"}</strong>
              </section>
              <section>
                <p className="kicker">Open interest</p>
                <strong>
                  {snapshot.openInterest ?? "Not in feed"}
                  {snapshot.openInterestChangePct != null && (
                    <em className={snapshot.openInterestChangePct >= 0 ? "pos" : "neg"}>
                      {" "}
                      ({signedPct(snapshot.openInterestChangePct)})
                    </em>
                  )}
                </strong>
              </section>
              <section>
                <p className="kicker">Catalyst</p>
                <strong>{catalyst || snapshot.catalyst || "—"}</strong>
              </section>
            </div>

            <p className="disclaimer">
              {snapshot.dataMode === "sample"
                ? "Sample values for illustration. Technical reading, not a recommendation."
                : "Live bars from the quote feed. Technical reading, not a recommendation."}{" "}
              Informational market context only. Not investment advice.
            </p>
          </>
        )}
      </aside>
    </div>
  );
}
