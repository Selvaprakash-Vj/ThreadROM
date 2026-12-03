THREADROM ENGINEERING WORKBENCH | W7.1 — Offline release candidate
Start with START_HERE.txt. Earlier version notes below are historical.

Private local browser application, using the existing immutable E3 offline snapshot.
No external libraries or network services; no solver, repository edits, raw FEM reads,
training, formal admission or production promotion. Only user-initiated JSON exports
write engineering assessment files. The browser UI is schematic, not generated CAD.

Windows launch (separate PowerShell window; do not interrupt an active FEM campaign):
  & 'D:\ThreadROM\.venv\Scripts\python.exe' -I -S -B .\workbench.py --owner-authorizes-exact-evidence --port 8767

The default snapshot is %LOCALAPPDATA%\TRM_Eng\E3_c092e7d5cbb6419e36b08262e04ab788cfbd129b205ec09b9c95bfb90cbe942e.
Use --snapshot with an explicit directory only if that exact manifest is elsewhere.
Use --check to validate the snapshot and one exact query without starting the server.
Use --port 8767 if 8765 is already occupied. Stop the WORKBENCH terminal with Ctrl+C.
The server binds only 127.0.0.1. Do not expose it through a proxy or port forwarding.

Features: select a frozen historical case; edit canonical physical inputs; view
conceptual joint geometry, analytical mechanics and per-thread load reference;
explore 192 nodal response statistics over 20 checkpoints for exact matching cases;
export full case and assessment JSON. Editing a case may remove exact FEM evidence.
The normalized solver path is not a physical time or applied load axis.
Novel ROM prediction is intentionally unavailable in this offline release.
The connected provider requires the exclusive owner-controlled window after R02.

Verification: Python compile and JavaScript syntax check; 10 archived portable
provider unit tests and 1 new local HTTP integration test passed using the archived
synthetic evidence fixture. Actual Windows private snapshot and browser visual
interaction have not been tested in the authoring environment. No live FEM results
are embedded in this package. This is W1, not final release or numerical certification.

W1.1 changes: fixed desktop viewport, independently scrollable input/result areas,
input tabs, always-visible preload and Assess/Reset, automatic preset assessment,
analytical summary metrics, collapsible checkpoint table and provenance.
Backend unchanged. Browser interactions tested with a single-case synthetic provider
fixture through a test-only request bridge (direct local navigation blocked in
authoring environment). Desktop 1366x768 and 1024x600, mobile 390x844 layouts
checked; exact/no-match, reset, history selector, export and stale result
invalidation passed. Windows live data and normal browser transport not retested.

W1.2: dropdown selectors use values observed in the pinned preset catalog; custom
entry remains available, subject to the unchanged provider's input and support checks.
Preload and external axial load display in kN, with canonical values preserved in N.
Client validation mirrors basic case contract requirements: nonblank strings, finite
values, positive dimensions, outer diameter > clearance diameter, nonnegative preload,
and friction coefficients from 0 to 1. This is not a full analytical/FEM feasibility
check. Preset match is a UI hint; provider evidence remains authoritative. No automatic
geometry resizing or material changes.
W1.2 browser tests passed using the single-case synthetic fixture and HTTP request bridge:
select/custom toggle, invalid dimension/friction checks, reset, exact canonical roundtrip,
no-match result, history selectors, export, 1366x768 geometry group without scrolling,
1024x600 desktop and mobile layouts. Actual full catalog and Windows remain to be tested.

W1.3: Auto-size on thread change is enabled by default; uncheck for manual geometry.
The three governed thread sizes and ISO 4017/4032 head/nut dimensions come from
the pinned snapshot's standards resolver. The default clearance is 1.1 times
nominal diameter, a ThreadROM research convention, NOT an ISO clearance-class claim.
Auto-size resets both holes and recommends a bolt length by rounding grip + nut
height + two pitches upward to a 5 mm increment (not verified stock availability).
It preserves thicknesses and viable outer diameters; if an outer diameter is
too small, it expands both to at least 3d. Preload, friction and materials are
retained. A nominal bolt proof-force reference is shown for supported steel
property classes; this is not a safe load or a recommendation. Review all loads.
Both client and server reject incompatible clearance, outer diameter equality,
unsupported thread/standard combination (server), and insufficient bolt length.
These are geometric feasibility checks, not full design acceptance. Reset loads
the exact preset without automatic resizing. Only the UI and local request guard
changed; the pinned provider remains intact.
Browser tests using a synthetic single-case provider and HTTP request bridge
passed automatic and manual M8/M10/M12 sizing, retained grip/preload, server
geometry rejection, analytical assessment, reset, exact canonical roundtrip,
history selection, no-match, export and stale-result invalidation. The geometry
panel fits at 1366x768 in this fixture. Actual Windows catalog remains untested.

W1.4: shared member outer/clearance diameters are edited once and mirrored into
both canonical layers, consistent with the existing joint topology. Independent
thickness controls remain. Auto-size increases insufficient bolt length when a
thickness edit is committed; valid existing lengths are retained. Suggest length
explicitly applies the existing research rounding rule. Preload is never changed.
Manual mode disables automatic resizing; the explicit suggestion button remains.
Material and property-class choices now come from the pinned research material
catalog and role allowlists (steel fastener, steel or EN AW-6082-T6 members;
bolt 8.8 and nut 8). Arbitrary identifiers are no longer offered. The material
panel shows catalog elastic constants and current product standards. The server
independently rejects unsupported role/class and negative separating load inputs.
Nominal proof force exceeding the reference is warned about, not certified.
No new standards, material strength models or ISO clearance classes introduced.
Browser and HTTP fixture tests passed shared dimension canonical export, automatic
grip resize, retained valid lengths, explicit length suggestion, material options,
negative external load rejection, server-side role and geometry checks, historical
preset reset, exact result export, no-match, FEM chart and stale-result handling.
Geometry panel fits at 1366x768 in fixture. Synthetic single-case fixture only;
actual Windows snapshot and full population need local verification. This package
is an isolated UI and request-guard update; pinned provider is unchanged.

W2.1: dedicated Geometry viewer with dependency-free orthographic 3D rendering,
software depth buffering, orbit by mouse or keyboard/buttons, exploded spacing,
zoom, reset and a dimensioned axial section. Nominal envelopes are computed from
the live canonical form and pinned catalog, not assessed results. Invalid inputs
clear the viewer; no stale geometry or evidence is asserted. Component colors
are identification colors, not material properties or computed field values.
Live dimensions include radial clearance and nominal bolt projection. Bearing
and two-pitch allowance notices are heuristic screening only. No actual thread
helix, detailed CAD, mesh or solver fields. Backend byte-identical to W1.4.
W1.4 regression and W2.1 browser interaction tests passed with the synthetic
single-case provider fixture and test-only HTTP request bridge, including orbit,
mouse drag, zoom, explode, reset, section visibility/dimensions, live thread change,
invalid input clearing, keyboard control, mobile width and exact report export.
Actual Windows operation and complete historical population remain to be verified.
Suggested local port: 8770. Do not interrupt the active FEM campaign.

W2.2: component isolation (bolt, nut and each member), auto-fit for selected
component, illustrative right-hand single-start external helix in bolt view,
and dedicated basic nominal thread profile with pitch, major/pitch/minor
 diameters and 60-degree flank angle. The full under-head bolt length is
illustrated as threaded; the nut bore remains an envelope. No tolerance,
root radius, runout, exact CAD, actual engagement or FEM field inference.
Helix rendering falls back to nominal envelope beyond 80 pitches. Invalid
inputs clear the viewer. Backend unchanged from W2.1. Fixture-backed browser
regression passed component isolation, orbit, section, nominal thread profile
for M8/M10/M12, long-bolt fallback, reset and canonical report export.
Actual Windows catalog and runtime responsiveness remain to be verified.
Suggested local port: 8771. Do not interrupt the active FEM campaign.

W3.1: Analytical tab now has four compact topics: load transfer, stiffness and
deformation, thread loads, and raw methods/data. The axial load sweep visualizes
only the existing analytical_joint_behaviour.py piecewise spring model. It checks
agreement with the provider's actual assessed state before displaying the plot.
Sweep values are illustrative, not canonical inputs, predictions or export values;
reset returns to the assessed external load. The sweep may exceed nominal proof
force and must not be interpreted as a safe load. Deformation and bearing values
are directly from the assessed backend; thread share bars are analytical spring
chain outputs, not local FEM stresses. No provider or Python server changes.
Browser regression tests passed on the synthetic fixture using the test-only
HTTP bridge, including nonzero external load, separation, reset, stale results,
thread bars and prior geometry/configurator interactions. Live Windows not tested.
Launch with --port 8772 in a separate Workbench terminal.

W3.2: dedicated Strength references topic, with governing analytical bolt
force, nominal tensile stress, nominal root-section stress, and proof/yield/
ultimate utilization from the existing provider. Reference stresses and force
references come from the resolved bolt material and tensile stress area.
Ratios and section stresses are checked for consistency before presentation.
Missing references are not treated as zero. A common bar scale preserves values
above 100%; the marker is a material reference, not a safety limit. No design
acceptance or failure prediction. This view does not change inputs or exports.
Fixture-backed browser regression passed previous tests, over-reference warnings,
missing references, mismatched utilization withholding and stale result clearing.
Python server unchanged from W3.1. Windows and live FEM data not tested here.
Suggested local port: 8773. Leave any active FEM campaign untouched.

W4.1: recorded-checkpoint inspection slider (20 discrete samples, no interpolation),
selected-region history extrema and exact checkpoint value, optional comparison
of all four solids for the same response and nodal statistic with common units,
and corresponding comparison table. No match/invalid data clears the plot.
Strength references now include a separate what-if external axial load slider;
uses the verified analytical spring equations and nominal catalog references,
not FEM or a safe load assessment. Preview does not modify assessed bars,
canonical inputs or report. Reset restores assessed external load. All prior
browser regressions plus new cursor, overlay, isolated state, reset and stale
clearing tests passed on synthetic fixture through test-only HTTP bridge.
Python backend unchanged. Windows and live response values not tested here.
Suggested local port: 8774. Keep active FEM campaign untouched.

W4.2: interactive strength preview bars and KPI values, fixed shared scale,
assessed reference markers and explicit preview/assessed labels. Reset restores
assessed display. Neither preview nor comparison changes canonical input or
assessment JSON. Optional two-case FEM overlay uses a new read-only local
/api/compare endpoint to resolve a historical case by its exact pinned hash,
never a rounded input reconstruction. Overlay requires matching solid region,
quantity, statistic, units, method and recorded checkpoint identities/grid.
Displays signed B minus A at the selected checkpoint, not a prediction error.
Normalized solver path is not a matched physical load; no causal conclusions.
Invalid identity or grid clears/withholds comparison; changing primary inputs
clears it; stale asynchronous responses are ignored. Primary assessment export
remains unchanged. Comparison provenance is available in the status tooltip.
Regression browser tests passed with two explicitly synthetic histories using
actual fixture-backed provider via test-only request bridge. Unknown hash
rejected, mismatched grid withheld, live preview/reset and assessed isolation
verified. No synthetic data or test bridge included in release. Solver, ROM,
analytical provider, offline snapshot and ThreadROM repository unchanged.
The HTTP adapter adds only the pinned comparison retrieval path. Actual Windows
snapshot testing still required. No spatial contour reconstruction or new
analytical/FEM metric equivalence assumed. Suggested local port: 8775.

W4.3 — Spatial FEM fields (offline viewer plus explicit raw export)
==============================================================
Install to its own directory. Existing Workbench and R02 execution remain unchanged.
Normal offline launch (no raw access):
  & 'D:\ThreadROM\.venv\Scripts\python.exe' -I -S -B .\workbench.py --owner-authorizes-exact-evidence --port 8776
The Spatial fields tab will honestly report that no field bundle is attached.
Only after R02 has ended and all other repo/evidence writers are stopped:
  & 'D:\ThreadROM\.venv\Scripts\python.exe' -I -B .\export_spatial.py --owner-confirms-exclusive-window --owner-authorizes-spatial-export
The exporter requires the pinned E3 checkpoint, original snapshot, exact original
atlas and policy, a selected snapshot case with matching diversified certificate,
fresh DA11 clearance, original certificate and deck/FRD/STA SHA pins. It does not
scan solver directories or read other cases' raw results. It streams the FRD and
reconciles all 192 final response statistics against the frozen history before
publishing a private bounded field bundle. The default destination is
%LOCALAPPDATA%\ThreadROM_Workbench_Fields. Record FIELD_RECEIPT_JSON.
Start a NEW Workbench process on another free port with the receipt values:
  & 'D:\ThreadROM\.venv\Scripts\python.exe' -I -S -B .\workbench.py --owner-authorizes-exact-evidence --port 8777 --field-bundle 'FULL_PATH_FROM_RECEIPT' --field-sha256 'SHA256_FROM_RECEIPT'
Use Spatial fields > Open attached field case (if needed) > Load matching spatial field.
The viewer is sampled real nodal coordinates (up to 6000 nodes per region, extrema
retained). It has no surface connectivity, nodal interpolation, field extrapolation,
deformed geometry, integration-point results, or ROM spatial reconstruction.
Only checkpoint 20 is exported. Stresses are reported/extrapolated nodal tensors;
strain is the solver-reported total strain without shear convention conversion.
It is not a mesh convergence, independent numerical or safety certification.
The offline viewer checks the explicit field hash, exact source pin, snapshot and
checkpoint, node identities and extrema; it does not re-read raw artifacts. Only
attach bundles from the verified exporter. The bundle hash provides integrity,
not independent authentication. R02 cases are not in the original snapshot.
Synthetic extractor tests and fixture-backed browser regressions passed locally;
actual Windows raw extraction and actual field rendering remain unverified.

W5.1 — Screened multi-response ROM workspace
============================================
Default launch stays OFFLINE and is safe to use during R02:
  & 'D:\ThreadROM\.venv\Scripts\python.exe' -I -S -B .\workbench.py --owner-authorizes-exact-evidence --port 8777

The ROM tab exposes 192 response selectors and explicit strict (default) or
exploratory research support. It does NOT generate offline predictions.
After R02 is terminal, live activation is separate:
  & 'D:\ThreadROM\.venv\Scripts\python.exe' -I -S -B .\workbench.py --owner-authorizes-exact-evidence --connect-rom --owner-confirms-exclusive-window --port 8777 --check
Only if this check passes and all solver/source/registry writers remain stopped,
repeat without --check. Close the connected Workbench before resuming any FEM
or repository/registry changes. Do not start it during gaps between CAL trials.
The terminal R02 report and exact reviewed checkpoint are required by this
version. No auto-discovery of a newer model or catalog, and no fallback when
connected verification fails. If the campaign report is missing, recover the
campaign evidence first; do not create a substitute receipt.

The local persistent child runs the existing pinned scripts/threadrom_engineering.py
JSON-lines provider, with the original venv dependencies, live clearance and
source checks. It is not a new inference model. It does not read raw FEM fields,
train, launch a solver or mutate the research population. The optional W4.3 field
bundle remains a separate input. Frozen baseline model and 20-case catalog only;
R02 cases are not included. Activation checks for running CalculiX processes once;
absence of all other writers is the owner's explicit responsibility.

Use ROM > Inspect support & errors first. This requests NO numerical prediction.
If the provider identifies a matching historical error stratum, inspect its maximum
absolute errors and count of geometry groups. Expand the tolerance controls and
enter YOUR two absolute tolerances in the selected response unit, and minimum
geometry group count (contract floor 2). Click Screen & request history. Strict
support is the default. Exploratory mode is explicit; it does not guarantee a
prediction. No automatically permissive tolerances. Only the original screened
provider can disclose a 20-point prediction; insufficient evidence or applicability
abstention must withhold it. No confidence/prediction intervals are claimed.
The ROM export is separate from the assessed analytical/exact FEM export. Local
round-trip time includes IPC and validation, excludes browser rendering; no new
performance certification is claimed.

Verification in authoring environment: previous fixture-backed browser regression
suite; new browser tests of strict abstention, evidence-only request, explicit
tolerances, visible plot, checkpoint selection, separate export, tight tolerance
rejection, unit and input invalidation; Python and JS syntax; synthetic IPC replay
and malformed-result/authority rejection. Full connected-provider unit tests were
attempted but could not collect: archived source lacks threadrom.engineering_completion.
The Windows live model connection is therefore NOT verified. Fixture screenshots
are synthetic and must not be interpreted as actual ThreadROM predictions.

W5.2 — Comparative ROM workspace
Launch offline on port 8778, using the same snapshot and flags as W5.1.
After explicit connected activation (see W5.1 instructions), a disclosed screened
prediction can be plotted with exact same-case FEM or as ROM minus FEM residual.
The comparison requires the exact source case hash, catalog identity, matching
response key and unit, finite 20-value histories, and matching normalized path
coordinates (absolute coordinate tolerance 1e-10). No cross-case residuals,
interpolation, or comparison if the prediction is withheld. A matching historical
case may be a training anchor: path MAE, maximum absolute residual and final signed
residual are descriptive, not independent validation or guaranteed error bounds.
Historical held-out quality remains separate, with explicit tolerance comparisons
and status-specific guidance. No automatic tolerance relaxation. Focus results
hides request controls without altering the request; Edit request restores them.
The existing ROM JSON export contains the screened provider query/result, not the
locally derived comparison metrics. No changes to Python provider/bridge/exporter.
Verification: fixture-backed browser regression suite and connected synthetic ROM
UI tests passed, including overlay/residual, mismatched grid/unit rejection,
missing exact history, focus toggle, abstentions, tolerance checks, stale result
invalidation, and separate export. IPC and malformed-result tests passed. Python
compilation and JS syntax checks passed. Synthetic screenshot timings and curves
are not scientific results. Full live connection remains unverified until R02 is
terminal and the exclusive Windows research window is confirmed.

W6.1 — Engineering report and provenance
Launch offline on port 8779. Assess a joint, choose a FEM response and (when
connected) complete a ROM query, then open Report & provenance. Download the
self-contained printable HTML report and open it locally in your browser;
use Print / Save as PDF for a PDF copy. A4 print CSS is provided. Consolidated
JSON contains the complete original assessed inputs/results plus optional selected
FEM history, current screened ROM query and compatible same-case residual metrics.
The original assessment JSON remains available. Full assessed FEM data remain
in the assessment JSON even when the selected FEM report section is unchecked.
Reports exclude strength/load what-if previews, other-case overlays and spatial
field data. The nominal section is illustrative, not CAD. Missing or withheld
results are explicitly identified; no design approval or qualification claimed.
The printable report includes canonical inputs, analytical data, selected history
plots/tables, available screened ROM result and provenance. Browser rendering and
fixture-backed offline/connected export tests passed, including original assessment
preservation and same-case residual metrics. A4 print styling is included but
physical/PDF print pagination has not been verified. Python backend unchanged.
Live Windows and real connected ROM verification remain pending.

W7.1 — Offline release candidate and launch verification
See START_HERE.txt for current launch steps (default port 8780). The launcher
verifies the package and calls release_check.py before starting the unchanged
engineering backend. Use -CheckOnly to stop after the offline check. The checker
validates all 20 pinned cases and their 76,800 values, exact/no-match/authorization
boundaries and 60 warmed deterministic provider queries. It does not inspect raw
FEM or activate connected ROM, and does not issue numerical certification.
Quick guide, keyboard focus outlines and updated mode guidance are included.
Report presentation refinement deferred. Prior version instructions above are
historical; the original explicit spatial and connected flags remain unchanged.

Direct Python fallback (offline only; no policy changes):
  & 'D:\ThreadROM\.venv\Scripts\python.exe' -I -S -B .\release_check.py --owner-authorizes-exact-evidence
  # Only launch if the preceding command succeeded.
  & 'D:\ThreadROM\.venv\Scripts\python.exe' -I -S -B .\workbench.py --owner-authorizes-exact-evidence --port 8780
