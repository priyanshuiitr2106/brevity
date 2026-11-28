import { ageLabel, money, signedPct } from "../format";
import type { NewsBrief } from "../types";
import { Sparkline } from "./Chart";

function TickerChips({
  brief,
  onOpen,
}: {
  brief: NewsBrief;
  onOpen: (symbol: string) => void;
}) {
  return (
    <>
      {brief.tickers.map((ticker) => (
        <button key={ticker.symbol} className="chip quote" onClick={() => onOpen(ticker.symbol)}>
          <span>{ticker.symbol}</span>
          {ticker.last != null && <strong>{money(ticker.currency, ticker.last)}</strong>}
          {ticker.changePct != null && (
            <em className={ticker.changePct < 0 ? "neg" : "pos"}>{signedPct(ticker.changePct)}</em>
          )}
        </button>
      ))}
    </>
  );
}

export function BriefCard({
  brief,
  note,
  editing,
  open,
  onNote,
  onToggleEdit,
  onToggleOpen,
  onSave,
  saved,
  onTechnicals,
}: {
  brief: NewsBrief;
  note: string;
  editing: boolean;
  open: boolean;
  saved: boolean;
  onNote: (value: string) => void;
  onToggleEdit: () => void;
  onToggleOpen: () => void;
  onSave: () => void;
  onTechnicals: (symbol: string) => void;
}) {
  const sparkDown = (brief.spark?.points.at(-1)?.v ?? 0) < (brief.spark?.points[0]?.v ?? 0);
  const symbol = brief.tickers[0]?.symbol;
  return (
    <article className="card">
      <header className="card-top">
        <div className="chips">
          <span className="chip lane">{brief.lane}</span>
          <TickerChips brief={brief} onOpen={onTechnicals} />
          {brief.dataMode === "sample" && <span className="chip sample">Sample data</span>}
        </div>
        <div className="card-meta">
          <span>
            {brief.wordCount} words · target {brief.wordTarget}
          </span>
          <span>{ageLabel(brief.publishedAt, brief.ageLabel)}</span>
          <button className={saved ? "icon-btn on" : "icon-btn"} onClick={onSave} aria-label="Save brief">
            {saved ? "●" : "○"}
          </button>
        </div>
      </header>
      <div className="card-main">
        <div>
          <h2>{brief.headline}</h2>
          <p>{open ? brief.bodyFull : brief.body}</p>
        </div>
        {brief.spark && brief.spark.points.length > 1 && (
          <div className="spark-box">
            <Sparkline points={brief.spark.points} down={sparkDown} />
            <span>
              {brief.spark.rsi != null ? `RSI ${brief.spark.rsi}` : "RSI"}
              {brief.spark.trend ? ` · ${brief.spark.trend}` : ""}
            </span>
          </div>
        )}
      </div>
      <div className="byline">
        {brief.source.url ? (
          <a href={brief.source.url} target="_blank" rel="noreferrer">
            {brief.source.name}
          </a>
        ) : (
          <span>{brief.source.name}</span>
        )}
        {brief.dedupedOutlets > 0 && (
          <span className="chip quiet">+{brief.dedupedOutlets} deduplicated outlets</span>
        )}
      </div>
      <div className="note">
        <div className="note-head">
          <span>Trader note</span>
          <button onClick={onToggleEdit}>{editing ? "Done" : "Edit"}</button>
        </div>
        {editing ? (
          <textarea value={note} onChange={(event) => onNote(event.target.value)} rows={3} />
        ) : (
          <p>{note || "Add a level or catalyst you are watching."}</p>
        )}
      </div>
      <div className="card-actions">
        <button className="primary" disabled={!symbol} onClick={() => symbol && onTechnicals(symbol)}>
          Show trade technicals
        </button>
        <button onClick={onToggleEdit}>Edit note</button>
        <button className="text" onClick={onToggleOpen}>
          {open ? "Close card" : "Open card"}
        </button>
      </div>
      <footer>
        <span>{brief.desk}</span>
        <span>Informational market context and third-party summary only. Not investment advice.</span>
      </footer>
    </article>
  );
}

export function VideoCard({ brief, saved, onSave }: { brief: NewsBrief; saved: boolean; onSave: () => void }) {
  const video = brief.video;
  if (!video) return null;
  return (
    <article className="card video-card">
      <header className="card-top">
        <div className="chips">
          <span className="chip lane">Video</span>
          <span className="chip lane">{brief.lane}</span>
          {brief.tickers.map((ticker) => (
            <span key={ticker.symbol} className="chip quote">
              <span>{ticker.symbol}</span>
              {ticker.last != null && <strong>{money(ticker.currency, ticker.last)}</strong>}
              {ticker.changePct != null && (
                <em className={ticker.changePct < 0 ? "neg" : "pos"}>{signedPct(ticker.changePct)}</em>
              )}
            </span>
          ))}
          {brief.dataMode === "sample" && <span className="chip sample">Sample data</span>}
        </div>
        <div className="card-meta">
          <span>{video.duration}</span>
          <span>{ageLabel(brief.publishedAt, brief.ageLabel)}</span>
          <button className={saved ? "icon-btn on" : "icon-btn"} onClick={onSave} aria-label="Save video">
            {saved ? "●" : "○"}
          </button>
        </div>
      </header>
      <p className="overlap">
        On your watchlist: {video.watchlistOverlap.join(", ")}
        <span className="chip quiet">{video.opinionLabel}</span>
      </p>
      <h2>{brief.headline}</h2>
      <p className="creator">
        {video.creator} {video.handle}
      </p>
      <p>{brief.body}</p>
      <div className="nested">
        <span className="play">{video.nestedDuration}</span>
        <div>
          <strong>{video.nestedClip}</strong>
          <span className="chip quiet">{video.nestedTag}</span>
          <p>{video.nestedNote}</p>
        </div>
      </div>
    </article>
  );
}
