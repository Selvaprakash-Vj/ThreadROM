# ThreadROM — Research reproduction and evidence preservation

**30 November 2026 | Research-only | Formal release open**

[Start here](../THREADROM_CURRENT_STATUS.md) · [Master progress](../THREADROM_MASTER_RESEARCH_PROGRESS_2026-11-30.md) · [Roadmap](../THREADROM_FORWARD_ROADMAP.md) · [Frozen M8 checkpoint](PHASE4_RESEARCH_CHECKPOINT_2026-11-30.md)

## 1. Environment and reproducibility scope

Verified Windows workspace: `D:\ThreadROM`; Python: `D:\ThreadROM\.venv\Scripts\python.exe`. Source checkpoint `f2670a7352d32232a11f2ab6c807d9d8cc499ada` on `main`. Record the actual Python/CalculiX versions, solver executable identity, dependency inventory and operating environment in future recovery documentation; they were not independently inspected for this narrative. Use exact source byte pins, including scoped `.gitattributes`. Do not normalize frozen scripts or revise hashes to bypass drift. A source-only Git clone is insufficient for live inference. Required source certificates, input snapshots and response records remain local. The selected research ZIP cannot restore every raw simulation or historical dependency.

## 2. Verify and run fixture tests

From the existing repository root in PowerShell:

```powershell
Set-Location 'D:\ThreadROM'
$python = '.\.venv\Scripts\python.exe'
git log -4 --oneline
git status --short
& $python --version
$tests = @(Get-ChildItem 'tests\test_phase4_*.py' | ForEach-Object { $_.FullName })
$tests += 'tests\unit\test_governed_solver_launch_reservation.py'
& $python -B -m pytest -q @tests
if ($LASTEXITCODE -ne 0) { throw 'Regression suite failed' }
```

Expected previously observed result: 268 tests passed, 28 subtests passed. The following fixture tests do not require live FEM or protected labels:

```powershell
foreach ($name in @(
    'threadrom_phase4_m5o_research_query_interface_v1.py',
    'threadrom_phase4_m6_expansion_planner_v1.py',
    'threadrom_phase4_m7_model_lifecycle_v1.py',
    'threadrom_phase4_m8_research_closure_audit_v1_1.py'
)) {
    & $python -B -u (Join-Path 'scripts' $name) --self-test
    if ($LASTEXITCODE -ne 0) { throw "Fixture failed: $name" }
}
```

Check source hashes against the immutable checkpoint records before live execution. Fixture success does not prove live dependency availability or formal physics validity.

## 3. Query the active research model (M5O)

```powershell
$script = '.\scripts\threadrom_phase4_m5o_research_query_interface_v1.py'
& $python -B -u $script --root (Get-Location).Path --owner-authorizes-research-query --local-research --demo
```

The verified demo includes observed input, a 1% preload increase that strict mode rejects and local mode accepts, and unsupported-thread abstention. The new configuration has no independently evaluated FEM response. For custom queries, export an actual supported example and edit it, preserving the 15 field names, types and units:

```powershell
$query = Join-Path $HOME 'Downloads\threadrom_query.json'
& $python -B -u $script --root (Get-Location).Path --owner-authorizes-research-query --example | Set-Content -Encoding UTF8 $query
if ($LASTEXITCODE -ne 0) { throw 'Example query failed' }
# Edit the JSON file before running the following command.
& $python -B -u $script --root (Get-Location).Path --owner-authorizes-research-query --query $query
# Explicit opt-in local mode only if appropriate for research:
& $python -B -u $script --root (Get-Location).Path --owner-authorizes-research-query --local-research --query $query
```

Batch accepts a JSON array of 1–100 queries. Strict is default, local is opt-in. The active model is M5L, not M7. Result fields show support, abstention, target and unit, no prediction interval, and `production_use_authorized: false`. Never use these predictions as certified design allowables.

| Input family | Canonical fields |
|---|---|
| Thread | `thread_designation` |
| Materials | `bolt_material_id`, `nut_material_id`, `head_member_material_id`, `nut_member_material_id` |
| Geometry (mm) | `head_member_thickness_mm`, `nut_member_thickness_mm`, `member_outer_diameter_mm`, `member_clearance_hole_diameter_mm` |
| Friction (dimensionless) | `thread_friction_coefficient`, `head_bearing_friction_coefficient`, `nut_bearing_friction_coefficient`, `member_interface_friction_coefficient` |
| Forces (N) | `target_preload_n`, `external_axial_load_n` (currently zero) |

## 4. Expansion planning and model replay

```powershell
& $python -B -u '.\scripts\threadrom_phase4_m6_expansion_planner_v1.py' --root (Get-Location).Path --owner-authorizes-expansion-planning
```

The frozen demo produces seven routes and an immutable baseline manifest. For custom planning, use `--requests <path>` with a JSON array of objects containing `target`, `intent`, and `inputs`. `target` is `member_shortening_v1`, intent is `RESEARCH_PREDICTION` or `QUALIFY_CONFIGURATION`, inputs use the M5O schema. Custom request mode prints the plan; it does not overwrite the frozen demo artifacts. A plan is not authorization to run FEM.

M7 reproduces the historical same-population challenger experiment only; it is not a generic future new-data training CLI. Rerun only if intentionally reproducing that experiment:

```powershell
& $python -B -u '.\scripts\threadrom_phase4_m7_model_lifecycle_v1.py' --root (Get-Location).Path --owner-authorizes-research-challenger
```

M8 verifies and archives the selected checkpoint, with explicit owner authorization. It is not necessary to rerun after a successful archive verification. The original path is outside the Git repository. The audit expects exact outputs; on existing output drift stop and investigate, never overwrite.

```powershell
$archive = 'D:\ThreadROM_Research_Backup\ThreadROM_Phase4_Research_Checkpoint_20261130.zip'
& $python -B -u '.\scripts\threadrom_phase4_m8_research_closure_audit_v1_1.py' --root (Get-Location).Path --archive $archive --owner-authorizes-research-checkpoint
```

## 5. Frozen identity register

Paths under `docs/phase4/` unless otherwise noted. These digests were reported by successful Windows execution or the verified checkpoint; the present documentation does not re-open private labels or rerun live authority checks. Treat the originals as source of truth.

| Artifact | SHA256 |
|---|---|
| M5G_RECOVERED_PUBLIC_ATLAS_INPUT_SNAPSHOT_v1_1.json | `1556d4318242e85ca4a713f244fa2be08d93cf11ae40e966b18bfa948c7cbfac` |
| M5K_CONSOLIDATED_TARGET_OBSERVATIONS_v1.json | `0a8a3d712064d108b54bc1ac188cc58a2c300e72255fc052995162acb4c322a1` |
| M5L_EXPLORATORY_GROUPED_ROM_v1.json | `2850b217a2bf07f11870e2b3f0931e2523d0135ab9e5c7853192bed097e455bb` |
| M5M_BOUNDED_RESEARCH_INFERENCE_v1.json | `fec9fad462eb9ce224d3f7ada2c52ad64f6951b5d01c8c38e386e746e67abe61` |
| M5N_LOCAL_SUPPORT_RESEARCH_EXPERIMENT_v1.json | `f117c7c801c9753c556af83613523db5b27f7d4212796687380db720f15e7988` |
| M6_RESEARCH_BASELINE_MANIFEST_v1.json | `05a8902b09dbac153c6b36fcae9d929c845bfb08061ef52ca767c41fcf8d72a9` |
| M6_EXPANSION_DEMO_PLAN_v1.json | `1058f622966ecdee303dd5b19ab661b88ade51088dff0383252549d1c907053e` |
| M7_RESEARCH_MODEL_LIFECYCLE_v1.json | `90997e2cdf95e78e53f94c535b89135c48a5e722e0ed38f0cad1c7f5708fdff0` |
| M8_RESEARCH_CLOSURE_AUDIT_v1.json | `4984d424c3b32c2de94efcc50b22071c4b5ef9d8620b0c6b8866edb6df855a59` |
| Private M8 ZIP (outside Git) | `484fadce4d160e12e01d05f815376fc8f440aefcf6f72442bbe9cb704d28b6b6` |

Active research version: `research-member-shortening-m5l-v1`. M7 candidate identity (canonical candidate-content SHA256, distinct from file digest): `0a025af68e84a97e0ed5a9786be21d550b69595cbe1bd196ad343f7d28f781ef`. Candidate not promoted.

Exact M5G–M5O source hashes: [CHECKPOINT_SOURCE_SHA256.json](CHECKPOINT_SOURCE_SHA256.json). Later verified sources:

| Script under `scripts/` | SHA256 |
|---|---|
| threadrom_phase4_m6_expansion_planner_v1.py | `5d78d3a7ce32a7a31bc5f16832dc9e3bc3d240bc63146d78e71e80f2ced38d23` |
| threadrom_phase4_m7_model_lifecycle_v1.py | `b275f824a4aa6e29174bf343238ed762adc7fc48bf676c352a64b81c172c9d0b` |
| threadrom_phase4_m8_research_closure_audit_v1_1.py | `7247f83256547f32f5111415d405adf2be7747f62c1e730409c1fb57fac0143a` |

## 6. Secure backup and recovery

Verify the archive byte digest with `Get-FileHash -LiteralPath $archive -Algorithm SHA256`. The 34-entry selected ZIP includes an internal manifest; M8 verified exact content and ZIP replay. Copy the original archive and sidecar to separate encrypted, access-controlled storage, then verify the copy. A second folder on the same drive is not a disaster-recovery backup. Preserve the original raw FEM output tree, geometry/mesh inputs, preparation and accepted history artifacts, authority records, environment and historical M4/M5F scripts separately. Protect sealed validation policy and content in the governed access boundary; do not inspect or export membership. No recursive public upload. Do not assume missing files are reconstructable from narrative reports.

Recovery sequence: restore source at known commit to separate workspace; verify source hashes and environment; restore evidence with original relative paths and restricted permissions; verify manifests; run isolated fixtures; request lawful case-bound source inspection for live queries; compare outputs; document missing dependencies. Do not solve again solely to replace lost documentation.

## 7. Future Git and documentation discipline

Stage explicit reviewed paths, never `git add .` in the evidence-bearing workspace. Verify index hashes for hash-pinned artifacts and whitespace checks; preserve `.gitattributes` rules. Do not stage private M8 ZIP, row-bearing local JSON records, raw simulation data or protected validation records without a separate governed review. The previous checkpoint contains source and selected narrative docs, not a complete reproducible dataset.

Maintain `THREADROM_CURRENT_STATUS.md` as the entry point, update the roadmap when a real gate closes, add dated milestone summaries and keep immutable source/evidence authorities unchanged. For each new model version report data eligibility, partitions, units, support scope, coverage, paired performance, candidate/parent IDs, authorization and known limitations.
