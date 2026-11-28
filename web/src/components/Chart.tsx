interface Point {
  t: string;
  v: number;
}

interface Level {
  name: string;
  value: number;
}

export function PriceChart({
  points,
  levels,
  currency,
  down,
}: {
  points: Point[];
  levels: Level[];
  currency: string;
  down: boolean;
}) {
  if (points.length < 2) return null;
  const width = 520;
  const height = 196;
  const left = 8;
  const right = 78;
  const top = 16;
  const bottom = 28;
  const values = [...points.map((point) => point.v), ...levels.map((level) => level.value)];
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const xAt = (index: number) =>
    left + (index / (points.length - 1)) * (width - left - right);
  const yAt = (value: number) => top + (1 - (value - min) / span) * (height - top - bottom);
  const line = points
    .map((point, index) => `${index === 0 ? "M" : "L"} ${xAt(index).toFixed(1)} ${yAt(point.v).toFixed(1)}`)
    .join(" ");
  const area = `${line} L ${xAt(points.length - 1).toFixed(1)} ${height - bottom} L ${xAt(0).toFixed(1)} ${height - bottom} Z`;
  const stroke = down ? "#ff5d73" : "#3ddc97";
  const labelIndexes = [0, Math.floor(points.length / 3), Math.floor((2 * points.length) / 3), points.length - 1];
  const formatTick = (raw: string) => {
    if (/^\d{1,2}$/.test(raw)) return raw;
    const date = new Date(raw);
    if (Number.isNaN(date.getTime())) return raw;
    return `${date.getDate()}`;
  };
  const formatLevel = (value: number) =>
    value.toLocaleString(currency === "INR" ? "en-IN" : "en-US", {
      maximumFractionDigits: 2,
      minimumFractionDigits: 2,
    });

  return (
    <svg className="price-chart" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Price and pivot levels">
      <defs>
        <linearGradient id="chart-fill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={stroke} stopOpacity="0.35" />
          <stop offset="100%" stopColor={stroke} stopOpacity="0" />
        </linearGradient>
      </defs>
      {[0.25, 0.5, 0.75].map((step) => (
        <line
          key={step}
          x1={left}
          x2={width - right}
          y1={top + step * (height - top - bottom)}
          y2={top + step * (height - top - bottom)}
          className="grid-line"
        />
      ))}
      <path d={area} fill="url(#chart-fill)" />
      <path d={line} fill="none" stroke={stroke} strokeWidth="2" />
      {levels.map((level) => (
        <g key={level.name}>
          <line
            x1={left}
            x2={width - right}
            y1={yAt(level.value)}
            y2={yAt(level.value)}
            className="level-line"
          />
          <text x={width - right + 8} y={yAt(level.value) + 4} className="level-tag">
            {level.name} {formatLevel(level.value)}
          </text>
        </g>
      ))}
      {labelIndexes.map((index) => (
        <text key={index} x={xAt(index)} y={height - 8} textAnchor="middle" className="axis-label">
          {formatTick(points[index].t)}
        </text>
      ))}
    </svg>
  );
}

export function Sparkline({ points, down }: { points: { v: number }[]; down: boolean }) {
  if (points.length < 2) return null;
  const width = 112;
  const height = 48;
  const min = Math.min(...points.map((point) => point.v));
  const max = Math.max(...points.map((point) => point.v));
  const span = max - min || 1;
  const d = points
    .map((point, index) => {
      const x = (index / (points.length - 1)) * width;
      const y = 4 + (1 - (point.v - min) / span) * (height - 8);
      return `${index === 0 ? "M" : "L"} ${x.toFixed(1)} ${y.toFixed(1)}`;
    })
    .join(" ");
  return (
    <svg className="spark" viewBox={`0 0 ${width} ${height}`} aria-hidden="true">
      <path d={d} fill="none" stroke={down ? "#ff5d73" : "#3ddc97"} strokeWidth="2" />
    </svg>
  );
}
