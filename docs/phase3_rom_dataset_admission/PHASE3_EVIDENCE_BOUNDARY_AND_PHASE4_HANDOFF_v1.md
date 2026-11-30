# ThreadROM — Phase 3 bounded evidence closure and Phase 4 handoff

**Completed:** 19/19 fine sentinel executions, 19/19 VV06-S1 diagnostics, 11/11 frozen cohort reviews.

**Not completed:** Phase 3 DA08 formal numerical certification, cohort transfer, DA01–DA12 dataset admission, and governed ROM partitioning. Therefore full Phase 3 ROM-admission closure is **not** claimed.

## Cohort decisions

| Cohort | Thread | Member material | Sentinels | Frozen-evidence review |
|---|---|---|---|---|
| C01 | M10x1.5 | member_aluminium_en_aw_6082_t6 | S01, S02 | DEFER_GOVERNING_EVIDENCE |
| C02 | M10x1.5 | member_aluminium_en_aw_6082_t6 | S03, S04, S05 | DEFER_GOVERNING_EVIDENCE |
| C03 | M10x1.5 | steel_member | S06 | DEFER_GOVERNING_EVIDENCE |
| C04 | M10x1.5 | steel_member | S07, S08, S09 | DEFER_GOVERNING_EVIDENCE |
| C05 | M12x1.75 | member_aluminium_en_aw_6082_t6 | S10 | CANDIDATE_FOR_FORMAL_CERTIFICATION_ONLY |
| C06 | M12x1.75 | member_aluminium_en_aw_6082_t6 | S11, S12 | BLOCK_NUMERICAL_REJECTION |
| C07 | M12x1.75 | steel_member | S13 | CANDIDATE_FOR_FORMAL_CERTIFICATION_ONLY |
| C08 | M12x1.75 | steel_member | S14, S15 | BLOCK_NUMERICAL_REJECTION |
| C09 | M8x1.25 | member_aluminium_en_aw_6082_t6 | S16, S17 | DEFER_GOVERNING_EVIDENCE |
| C10 | M8x1.25 | member_aluminium_en_aw_6082_t6 | S18 | DEFER_GOVERNING_EVIDENCE |
| C11 | M8x1.25 | steel_member | S19 | DEFER_GOVERNING_EVIDENCE |

## Consequences for the v1 ROM

- **C05/S10 and C07/S13:** candidates for formal target-specific certification, not certified samples.
- **C06/C08:** medium-mesh rejection blocks corresponding transfer.
- **C01–C04 and C09–C11:** incomplete governing-force evidence; transfer deferred, no extrapolation.
- **S14:** non-governing 5 kN member-shortening reject is retained as an exception.
- **S10/S13:** same medium-mesh bytes; confirm deck/material lineage before certification.
- **ROM architecture:** may proceed; FEM-based training cannot proceed without admitted, partitioned rows.

## Immutable evidence

This document is paired with `phase3_evidence_boundary_and_phase4_handoff_v1.json`
SHA256: `b8b1bc4c469e703129355702fb33c78d14889a8c6e35501b8b11f2939e5410e4`.
Both records are derived from pinned evidence. Neither is a numerical certificate or an approval.
