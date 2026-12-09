import type { PcaCluster, PcaPoint } from '../types'

const POP_COLORS: Record<string, string> = {
  SYN_TH_N: '#38bdf8',
  SYN_TH_C: '#34d399',
  SYN_TH_S: '#fbbf24',
  SYN_EAS: '#c084fc',
}

interface PcaPlotProps {
  points: PcaPoint[]
  clusters: PcaCluster[]
  varianceExplained: [number, number]
  selectedPop: string
  onSelectPop: (pop: string) => void
}

export function PcaPlot({
  points,
  clusters,
  varianceExplained,
  selectedPop,
  onSelectPop,
}: PcaPlotProps) {
  const width = 560
  const height = 340
  const pad = 42

  const allX = points.map((p) => p.pc1)
  const allY = points.map((p) => p.pc2)
  const minX = Math.min(...allX, -1)
  const maxX = Math.max(...allX, 1)
  const minY = Math.min(...allY, -1)
  const maxY = Math.max(...allY, 1)

  const scaleX = (x: number) =>
    pad + ((x - minX) / (maxX - minX || 1)) * (width - pad * 2)
  const scaleY = (y: number) =>
    height - pad - ((y - minY) / (maxY - minY || 1)) * (height - pad * 2)

  const visiblePoints =
    selectedPop === 'ALL'
      ? points
      : points.filter((p) => p.pop_group === selectedPop)

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() => onSelectPop('ALL')}
          className={`rounded-full px-3 py-1 text-xs font-medium transition ${
            selectedPop === 'ALL'
              ? 'bg-slate-100 text-slate-900'
              : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
          }`}
        >
          All ({points.length})
        </button>
        {clusters.map((c) => {
          const active = selectedPop === c.pop_group
          return (
            <button
              key={c.pop_group}
              type="button"
              onClick={() => onSelectPop(active ? 'ALL' : c.pop_group)}
              className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium transition ${
                active
                  ? 'bg-slate-100 text-slate-900'
                  : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
              }`}
            >
              <span
                className="inline-block h-2.5 w-2.5 rounded-full"
                style={{ backgroundColor: POP_COLORS[c.pop_group] ?? '#94a3b8' }}
                aria-hidden="true"
              />
              {c.pop_group} (n={c.n})
            </button>
          )
        })}
      </div>

      <svg
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label="PCA scatter plot of synthetic population clusters (anonymized, no sample IDs)"
        className="w-full rounded-xl border border-slate-800 bg-slate-950/70"
      >
        <line
          x1={pad}
          y1={height - pad}
          x2={width - pad}
          y2={height - pad}
          stroke="#334155"
          strokeWidth="1"
        />
        <line
          x1={pad}
          y1={pad}
          x2={pad}
          y2={height - pad}
          stroke="#334155"
          strokeWidth="1"
        />

        {visiblePoints.map((pt, idx) => (
          <circle
            key={`${pt.pop_group}-${idx}`}
            cx={scaleX(pt.pc1)}
            cy={scaleY(pt.pc2)}
            r={4.2}
            fill={POP_COLORS[pt.pop_group] ?? '#94a3b8'}
            fillOpacity={0.82}
          />
        ))}

        {clusters
          .filter((c) => selectedPop === 'ALL' || c.pop_group === selectedPop)
          .map((c) => (
            <g key={`centroid-${c.pop_group}`}>
              <circle
                cx={scaleX(c.pc1_mean)}
                cy={scaleY(c.pc2_mean)}
                r={7}
                fill="none"
                stroke="#f8fafc"
                strokeWidth="1.75"
              />
            </g>
          ))}

        <text
          x={width / 2}
          y={height - 12}
          textAnchor="middle"
          fill="#94a3b8"
          fontSize="11"
        >
          PC1 ({(varianceExplained[0] * 100).toFixed(1)}% var)
        </text>
        <text
          x={14}
          y={height / 2}
          textAnchor="middle"
          fill="#94a3b8"
          fontSize="11"
          transform={`rotate(-90 14 ${height / 2})`}
        >
          PC2 ({(varianceExplained[1] * 100).toFixed(1)}% var)
        </text>
      </svg>
    </div>
  )
}
