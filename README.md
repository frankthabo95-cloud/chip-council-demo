# Chip Council

Vanguard Coherent Systems — Vanguard Intelligence.

**Core product (original plan, 2026-12-16): Chip Council is an
autonomous chip designer run by a council.** Idea/spec in → the council
designs, attacks, verifies, and repairs → real tools judge truth →
proof/GDS out. That is the product; everything below is added around
it, never a replacement for it.

- **Layer 1 — Paid wedge (added):** spec-to-verification triage,
  mutation blind-spot discovery, ledger-backed verdicts, human
  sign-off stays with the customer.
- **Layer 2 — Giant layer (experimental):** autonomous physical
  infrastructure, council attack/repair loops, reproducible
  benchmarks. Not a sign-off claim.

Delaware C-Corp is a roadmap target only. No incorporation, founder/
executive title, customer, logo, or borrowed-benchmark claim is made.

Public results ledger: https://vanguardcoherent.netlify.app/results

Live preview app: https://chip-council-demo.onrender.com
(local Triage Console below is **not deployed yet** — parent decides
push with Vanguard)

## What works today

- Phone-usable preview app: sign up / log in, type a chip idea, run
  **Seal → Design → Attack → Verdict**, keep run history, and download
  a run brief. The create-a-chip original-plan flow stays front and
  centre.
- **Triage Console (Layer 1, local):** ledger-driven view wired to
  `ledger.json` — suites, mutation, physical rows with separated DRC
  fields, guard flags, and one end-to-end sample walkthrough.
  Endpoints: `/api/triage`, `/triage.json`, `/walkthrough.json`,
  `/ledger.json`.
- **Parser guard (`triage.py`):** ingests WNS/TNS + routing-iteration
  logs + mutation blind spots; keeps Magic DRC, KLayout DRC, LVS,
  route iter0, and route final iteration separate; blocks flat
  "DRC 0", timing-pass, and non-monotonic fmax claims; preserves
  rv32 as PENDING / NOT_CAPTURED.
- Internal verification suites, **non-ratified and not official
  compliance**: Arch Directed **687/687** across 177 cases;
  Compliance2 **975/975** across 282 cases.
- Planted-fault (mutation) testing: **329/348** caught, blind spots
  **#307** (mcounteren reset) and **#339** (REM/REMU remainder sign)
  open and named.
- Sky130/OpenROAD `rate_gate` (core 16,407 µm², GDS present):
  100 MHz WNS -4.41 ns, route iter0 642, final UNVERIFIED;
  ~69 MHz WNS -1.37 ns, route iter0 553, final iter4 0 — both
  TIMING_FAIL at SS, file-proven, Magic/KLayout DRC 0, LVS 0.
  A reported 60 MHz run (WNS -1.58 ns, iter0 657) is
  **REPORTED_NOT_FILE_PROVEN** with final-iteration route DRC
  UNVERIFIED — never a verified baseline. WNS is non-monotonic, so
  no fmax claim until the worst path is inspected. rv32 @ 50 MHz is
  PENDING / NOT_CAPTURED.
- Commit metadata in the ledger (app `622c4fe`, README `9832730`) is
  a source label from repo history, not proof of the numbers.
- A local infrastructure layer (engine, API, payments-ready code)
  exists and is tested locally, but it is **not deployed** as the
  paid product yet.

## Sample walkthrough

Failing constraint (rate_gate ~69 MHz, WNS -1.37 ns, file-proven) →
mutation blind spots #307/#339 → ranked root-cause hypotheses →
auditable **proposed** repair diff (`PROPOSED_NOT_APPLIED`, verdict
stays NOT YET JUDGED) → diffed ledger proof: before/after SHA-256
hashes, only `proposed_repairs` changed, no measured number changed,
no PASS created. Export: `/walkthrough.json`.

## What does not work / is not claimed yet

- The hosted app is a **preview engine**: spec seal,
  architecture/RTL sketch, and named attack checks. It does not run
  in-app place-and-route, timing, DRC, or LVS sign-off.
- Verdicts are `READY FOR ENGINEER REVIEW` or `NOT YET JUDGED` —
  never a silicon-proof claim.
- No official ratified architecture suite has been run yet.
- No customer bake-off has happened yet, so no faster/cheaper claim
  against an incumbent flow is made.
- Payments are not configured in the live preview, so it cannot
  charge customers yet.
- Free-host accounts/runs can reset when the instance restarts;
  download the run brief to keep a record.

## Looking for first testers

We are looking for two small RISC-V, FPGA/ASIC, or university
tape-out teams willing to test one RTL block and give blunt feedback
on whether the checks catch anything useful. Free feedback call
first; a small paid pilot only if the test earns it.

Contact: vanguardcoherent@gmail.com

## Run / deploy (Render free tier, $0)

- No dependencies: Python 3 standard library only. Deploy set must
  include `app.py`, `triage.py`, `ledger.json`, `render.yaml`.
- Start command: `python app.py` (honours `PORT`).
- Health check: `/health`.
- Accounts/runs persist to `data.json` (override with `DATA_FILE`)
  when the filesystem allows; passwords are PBKDF2-hashed.

## Test

`python3 test_app.py` — auth + design + verdict + history + triage.
`python3 test_triage.py` — parser guard + walkthrough.

## Schema & Provenance Lock (`results-provenance/1`)

Every JSON export (`/ledger.json`, `/api/triage`, `/triage.json`,
`/walkthrough.json`) carries, per physical row: `file_proven`
(boolean), `source_sha` (GDS sha256 for file-proven rows; explicit
`null` + `source_sha_status: UNVERIFIED` + reason otherwise — never
invented), and `route_stage` distinguishing `iter0` from the final
iteration. rv32 @ 50 MHz is hard-coded `PENDING / NOT_CAPTURED`,
`file_proven: false`, `source_sha: null`. Magic DRC, KLayout DRC,
LVS and route DRC are always separate fields; a flattened `drc`
field fails `validate_export_schema`. Guard tests fail if UI/API
code flattens those fields into a single 0 or computes/claims fmax
across non-monotonic periods (negative fixtures included). The
walkthrough is strictly Layer 1 triage: `human_sign_off_required:
true`, `layer2_claim: false`, separate from Layer 2 autonomous
physical claims. Note: the Netlify website `/results` export is a
separate surface; schema parity there is still owed on its next
redeploy.
