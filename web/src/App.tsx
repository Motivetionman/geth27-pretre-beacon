import { useEffect, useState, type FormEvent } from 'react'
import { PcaPlot } from './components/PcaPlot'
import type {
  BeaconQueryResponse,
  PcaResponse,
  QcSummary,
  ReportResponse,
} from './types'

const API_BASE = import.meta.env.VITE_API_BASE ?? '/api'

export function App() {
  const [qc, setQc] = useState<QcSummary | null>(null)
  const [pca, setPca] = useState<PcaResponse | null>(null)
  const [beacon, setBeacon] = useState<BeaconQueryResponse | null>(null)
  const [report, setReport] = useState<ReportResponse | null>(null)
  const [lang, setLang] = useState<'th' | 'en'>('th')
  const [selectedPop, setSelectedPop] = useState<string>('ALL')
  const [geneQuery, setGeneQuery] = useState<string>('')
  const [chromQuery, setChromQuery] = useState<string>('')
  const [error, setError] = useState<string | null>(null)
  const [loadingBeacon, setLoadingBeacon] = useState<boolean>(false)

  useEffect(() => {
    let active = true
    async function loadInitial() {
      try {
        const [qcRes, pcaRes, beaconRes] = await Promise.all([
          fetch(`${API_BASE}/summary/qc`),
          fetch(`${API_BASE}/summary/pca`),
          fetch(`${API_BASE}/beacon/query?limit=30`),
        ])
        if (!qcRes.ok || !pcaRes.ok || !beaconRes.ok) {
          throw new Error('Cannot reach Pre-TRE Beacon API (start uvicorn api.main:app)')
        }
        const [qcJson, pcaJson, beaconJson] = await Promise.all([
          qcRes.json(),
          pcaRes.json(),
          beaconRes.json(),
        ])
        if (!active) return
        setQc(qcJson.qc)
        setPca(pcaJson)
        setBeacon(beaconJson)
        setError(null)
      } catch (err) {
        if (!active) return
        setError(err instanceof Error ? err.message : 'Unknown API error')
      }
    }
    loadInitial()
    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    let active = true
    fetch(`${API_BASE}/summary/report?lang=${lang}`)
      .then((res) => (res.ok ? res.json() : null))
      .then((data: ReportResponse | null) => {
        if (active && data) setReport(data)
      })
      .catch(() => {})
    return () => {
      active = false
    }
  }, [lang])

  async function handleBeaconSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setLoadingBeacon(true)
    const params = new URLSearchParams({ limit: '50' })
    if (geneQuery.trim()) params.set('gene', geneQuery.trim())
    if (chromQuery.trim()) params.set('chrom', chromQuery.trim())

    try {
      const res = await fetch(`${API_BASE}/beacon/query?${params.toString()}`)
      if (!res.ok) throw new Error('Beacon query failed')
      const data: BeaconQueryResponse = await res.json()
      setBeacon(data)
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Beacon query error')
    } finally {
      setLoadingBeacon(false)
    }
  }

  const maxMafCount = qc
    ? Math.max(...Object.values(qc.maf_bins), 1)
    : 1

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/70 backdrop-blur">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 py-4">
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-white">
              GeTH27 Pre-TRE &amp; Beacon Explorer
            </h1>
            <p className="text-xs text-slate-400">
              Aggregate-only synthetic genomics QC, Airlock gate &amp; Beacon query dashboard
            </p>
          </div>
          <div className="flex items-center gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/40 bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-300">
              <span className="h-2 w-2 rounded-full bg-emerald-400" aria-hidden="true" />
              Airlock Verified · Synthetic Only
            </span>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-6 px-4 py-6">
        {error && (
          <div
            role="alert"
            className="rounded-xl border border-amber-500/40 bg-amber-500/10 p-4 text-sm text-amber-200"
          >
            {error}
          </div>
        )}

        {/* KPI Cards */}
        {qc && (
          <section aria-label="Cohort QC overview" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
              <p className="text-xs text-slate-400">Synthetic Samples</p>
              <p className="mt-1 text-2xl font-semibold text-white">{qc.total_samples}</p>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
              <p className="text-xs text-slate-400">Total Variants (PASS)</p>
              <p className="mt-1 text-2xl font-semibold text-white">
                {qc.total_variants}{' '}
                <span className="text-sm font-normal text-emerald-400">({qc.pass_variants})</span>
              </p>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
              <p className="text-xs text-slate-400">Mean Call Rate</p>
              <p className="mt-1 text-2xl font-semibold text-white">
                {(qc.mean_call_rate * 100).toFixed(2)}%
              </p>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
              <p className="text-xs text-slate-400">Ti / Tv Ratio</p>
              <p className="mt-1 text-2xl font-semibold text-white">{qc.ti_tv_ratio}</p>
            </div>
          </section>
        )}

        {/* Plain-Language Aggregate Summary */}
        <section
          aria-labelledby="summary-heading"
          className="rounded-xl border border-slate-800 bg-slate-900/60 p-5"
        >
          <div className="mb-3 flex items-center justify-between gap-3">
            <h2 id="summary-heading" className="text-base font-semibold text-white">
              Aggregate Summary Report
            </h2>
            <div className="inline-flex rounded-lg border border-slate-700 bg-slate-950 p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setLang('th')}
                className={`rounded-md px-2.5 py-1 font-medium ${
                  lang === 'th' ? 'bg-sky-500 text-slate-950' : 'text-slate-300'
                }`}
              >
                TH
              </button>
              <button
                type="button"
                onClick={() => setLang('en')}
                className={`rounded-md px-2.5 py-1 font-medium ${
                  lang === 'en' ? 'bg-sky-500 text-slate-950' : 'text-slate-300'
                }`}
              >
                EN
              </button>
            </div>
          </div>
          <p className="text-sm leading-relaxed text-slate-300">
            {report ? report.summary : 'Loading aggregate report...'}
          </p>
        </section>

        {/* PCA + MAF Distribution */}
        <div className="grid gap-6 lg:grid-cols-3">
          <section
            aria-labelledby="pca-heading"
            className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 lg:col-span-2"
          >
            <h2 id="pca-heading" className="mb-3 text-base font-semibold text-white">
              Anonymized Population PCA
            </h2>
            {pca ? (
              <PcaPlot
                points={pca.points}
                clusters={pca.clusters}
                varianceExplained={pca.variance_explained}
                selectedPop={selectedPop}
                onSelectPop={setSelectedPop}
              />
            ) : (
              <p className="text-sm text-slate-400">Loading PCA plot...</p>
            )}
          </section>

          <section
            aria-labelledby="maf-heading"
            className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 space-y-5"
          >
            <div>
              <h2 id="maf-heading" className="mb-3 text-base font-semibold text-white">
                MAF Distribution
              </h2>
              {qc && (
                <div className="space-y-2.5">
                  {Object.entries(qc.maf_bins).map(([bin, count]) => (
                    <div key={bin} className="space-y-1">
                      <div className="flex justify-between text-xs text-slate-300">
                        <span>{bin}</span>
                        <span>{count}</span>
                      </div>
                      <div className="h-2 overflow-hidden rounded-full bg-slate-800">
                        <div
                          className="h-full rounded-full bg-sky-400"
                          style={{ width: `${(count / maxMafCount) * 100}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {qc && (
              <div>
                <h3 className="mb-2 text-sm font-semibold text-white">
                  Synthetic Population QC
                </h3>
                <div
                  tabIndex={0}
                  role="region"
                  aria-label="Synthetic population QC summary"
                  className="overflow-x-auto"
                >
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-800 text-slate-400">
                      <tr>
                        <th className="py-1.5 pr-2">Group</th>
                        <th className="py-1.5 pr-2">n</th>
                        <th className="py-1.5">Mean Het</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70 text-slate-200">
                      {qc.per_pop_summary.map((row) => (
                        <tr key={row.pop_group}>
                          <th className="py-1.5 pr-2 font-medium">{row.pop_group}</th>
                          <td className="py-1.5 pr-2">{row.n}</td>
                          <td className="py-1.5">{row.mean_heterozygosity.toFixed(4)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </section>
        </div>

        {/* Beacon Variant Query */}
        <section
          aria-labelledby="beacon-heading"
          className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 space-y-4"
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 id="beacon-heading" className="text-base font-semibold text-white">
              Beacon Aggregate Variant Query
            </h2>
            <p role="status" aria-live="polite" className="text-xs text-slate-400">
              {beacon ? `${beacon.total_matches} matching variants` : ''}
            </p>
          </div>

          <search>
            <form onSubmit={handleBeaconSubmit} className="flex flex-wrap items-end gap-3">
              <div className="flex flex-col gap-1">
                <label htmlFor="gene-input" className="text-xs font-medium text-slate-300">
                  Synthetic Gene
                </label>
                <input
                  id="gene-input"
                  name="gene"
                  type="search"
                  value={geneQuery}
                  onChange={(e) => setGeneQuery(e.target.value)}
                  placeholder="e.g. SYN_CYP2C19"
                  autoCorrect="off"
                  autoCapitalize="none"
                  spellCheck={false}
                  enterKeyHint="search"
                  className="min-h-10 rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-white placeholder:text-slate-500 focus-visible:outline-2 focus-visible:outline-sky-400"
                />
              </div>

              <div className="flex flex-col gap-1">
                <label htmlFor="chrom-input" className="text-xs font-medium text-slate-300">
                  Chromosome
                </label>
                <input
                  id="chrom-input"
                  name="chrom"
                  type="text"
                  value={chromQuery}
                  onChange={(e) => setChromQuery(e.target.value)}
                  placeholder="e.g. chr10"
                  autoCorrect="off"
                  autoCapitalize="none"
                  spellCheck={false}
                  enterKeyHint="search"
                  className="min-h-10 rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-white placeholder:text-slate-500 focus-visible:outline-2 focus-visible:outline-sky-400"
                />
              </div>

              <button
                type="submit"
                disabled={loadingBeacon}
                className="min-h-10 rounded-lg bg-sky-500 px-4 text-sm font-medium text-slate-950 transition hover:bg-sky-400 disabled:opacity-60"
              >
                {loadingBeacon ? 'Querying...' : 'Query Beacon'}
              </button>
            </form>
          </search>

          {beacon && (
            <div
              tabIndex={0}
              role="region"
              aria-labelledby="beacon-table-caption"
              className="table-wrapper rounded-lg border border-slate-800"
            >
              <table className="w-full border-collapse text-left text-xs">
                <caption id="beacon-table-caption" className="sr-only">
                  Beacon aggregate variant frequency results
                </caption>
                <thead className="bg-slate-900 text-slate-400">
                  <tr>
                    <th className="px-3 py-2">Variant</th>
                    <th className="px-3 py-2">Gene</th>
                    <th className="px-3 py-2">Position</th>
                    <th className="px-3 py-2">Alleles</th>
                    <th className="px-3 py-2">Cohort AF</th>
                    <th className="px-3 py-2">Mock Ref AF</th>
                    <th className="px-3 py-2">Delta</th>
                    <th className="px-3 py-2">Clinical</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/80 text-slate-200">
                  {beacon.results.map((v) => (
                    <tr key={v.id} className="hover:bg-slate-800/40">
                      <th className="px-3 py-2 font-mono font-medium text-sky-300">{v.id}</th>
                      <td className="px-3 py-2">{v.gene}</td>
                      <td className="px-3 py-2 font-mono">
                        {v.chrom}:{v.pos.toLocaleString()}
                      </td>
                      <td className="px-3 py-2 font-mono">
                        {v.ref}&gt;{v.alt}
                      </td>
                      <td className="px-3 py-2 font-mono">
                        {v.suppressed ? (
                          <span className="rounded bg-amber-500/20 px-1.5 py-0.5 text-amber-300">
                            suppressed
                          </span>
                        ) : (
                          v.af.toFixed(4)
                        )}
                      </td>
                      <td className="px-3 py-2 font-mono text-slate-400">
                        {v.reference_af_mock.toFixed(4)}
                      </td>
                      <td className="px-3 py-2 font-mono">
                        {v.af_delta >= 0 ? `+${v.af_delta.toFixed(4)}` : v.af_delta.toFixed(4)}
                      </td>
                      <td className="px-3 py-2">{v.clnsig}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </main>
    </div>
  )
}

export default App
