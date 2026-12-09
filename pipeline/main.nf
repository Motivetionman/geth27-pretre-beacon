nextflow.enable.dsl = 2

params.samples  = 80
params.variants = 120
params.seed     = 42
params.outdir   = "${projectDir}/data"

process GENERATE_SYNTHETIC_VCF {
    output:
    path "synthetic_cohort.vcf", emit: vcf
    path "samples_manifest.tsv", emit: manifest

    script:
    """
    python -m pipeline.synthetic_vcf \
        --output-dir . \
        --samples ${params.samples} \
        --variants ${params.variants} \
        --seed ${params.seed}
    """
}

process COMPUTE_QC_PCA {
    input:
    path vcf
    path manifest

    output:
    path "aggregate_summary.json", emit: summary

    script:
    """
    python -m pipeline.qc_pca \
        --vcf ${vcf} \
        --manifest ${manifest} \
        --output aggregate_summary.json
    """
}

process AIRLOCK_VALIDATE {
    publishDir "${params.outdir}/airlock_export", mode: 'copy'

    input:
    path summary

    output:
    path "airlock_approved_summary.json"

    script:
    """
    python -m pipeline.airlock_validator \
        --input ${summary} \
        --output airlock_approved_summary.json
    """
}

workflow {
    raw_ch = GENERATE_SYNTHETIC_VCF()
    qc_ch  = COMPUTE_QC_PCA(raw_ch.vcf, raw_ch.manifest)
    AIRLOCK_VALIDATE(qc_ch.summary)
}
