export interface PopSummary {
  pop_group: string
  n: number
  mean_heterozygosity: number
}

export interface QcSummary {
  total_samples: number
  total_variants: number
  pass_variants: number
  mean_call_rate: number
  min_call_rate: number
  ti_tv_ratio: number
  maf_bins: Record<string, number>
  per_pop_summary: PopSummary[]
}

export interface PcaCluster {
  pop_group: string
  n: number
  pc1_mean: number
  pc2_mean: number
  pc1_std: number
  pc2_std: number
}

export interface PcaPoint {
  pop_group: string
  pc1: number
  pc2: number
}

export interface PcaResponse {
  synthetic_only: boolean
  variance_explained: [number, number]
  clusters: PcaCluster[]
  points: PcaPoint[]
}

export interface BeaconVariant {
  chrom: string
  pos: number
  id: string
  ref: string
  alt: string
  gene: string
  clnsig: string
  exists: boolean
  ac: number
  an: number
  af: number
  call_rate: number
  hwe_p: number
  suppressed: boolean
  reference_af_mock: number
  reference_source: string
  af_delta: number
}

export interface BeaconQueryResponse {
  synthetic_only: boolean
  total_matches: number
  results: BeaconVariant[]
}

export interface ReportResponse {
  synthetic_only: boolean
  airlock_verified: boolean
  mode: string
  lang: 'th' | 'en'
  summary: string
}
