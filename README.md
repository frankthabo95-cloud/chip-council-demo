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
— the 60 MHz `rate_gate` TIMING PASS below is live there.

Live preview app: https://chip-council-demo.onrender.com
— preview / Triage Console only (see honest boundaries below); it is
not the full paid product and it is not a sign-off claim.

## Headline result — 2027-01-02

**Sky130/OpenROAD `rate_gate` @ 60 MHz (16.67 ns target, never
lowered): TIMING PASS, attempt 7, Saturday 2027-01-02.**

- All 9 corners: setup and hold PASS.
- Worst slack: **+0.06289 ns** (`max_ss`).
- File-proven: `results.json` artifact in workspace; Evidence Graph
  hash `48521455`, graph diff `42154fbe`.
- Separate physical checks, never collapsed into one number:
  Magic DRC **0**, KLayout DRC **0**, antenna **0**, LVS **0**.
- Route DRC by iteration: **385 / 175 / 157 / 10 / 0** (final 0).
- GDS: **3,159,200 bytes**, SHA `ff57c78b…`.
- Attempt progression (worst slack, ns):
  -0.827 / -1.411 / -0.664 / -0.245 / -0.106 / -1.126 / **+0.06289**.

This closes timing for this `rate_gate` block at 60 MHz. It is not
full-chip sign-off, not a foundry sign-off claim, and not an fmax
claim beyond the tested 60 MHz target.

## What works today

- Phone-usable preview app: sign up / log in, type a chip idea, run
  **Seal → Design → Attack → Verdict**, keep run history, and download
  a run brief. The create-a-chip original-plan flow stays front and
  centre.
- **Triage Console (Layer 1):** ledger-driven view wired to
  `ledger.json` — suites, mutation, physical rows with separated DRC
  fields, guard flags, and one end-to-end sample walkthrough.
  Endpoints: `/api/triage`, `/triage.json`, `/walkthrough.json`,
  `/ledger.json`. The hosted Render app is a preview/triage surface,
  not the full paid autonomous-design product.
- **Parser guard (`triage.py`):** ingests WNS/TNS + routing-iteration
  logs + mutation blind spots; keeps Magic DRC, KLayout DRC, LVS,
  route iter0, and route final iteration separate; blocks flat
  "DRC 0" claims and claims without file proof; preserves rv32 as
  PENDING / NOT_CAPTURED with no claim until a captured run exists
  (Colab disconnected twice on 2027-01-02, no metrics captured).
- Internal verification suites, **non-ratified and not official
  compliance**: Arch Directed **687/687** across 177 cases;
  Compliance2 **975/975** across 282 cases.
- Planted-fault (mutation) testing: **379/396 (95.71%)** caught.
  Blind spot **#357** (busy-flag clear on walk-abort interrupt
  unchecked) was killed 2027-01-02 by a targeted interrupt +
  checked multiply/divide suite (19/19 baseline, mutant 15/19).
  Remaining 17 survivors are classified equivalent-in-simulation;
  0 real blind spots remain in this set. Earlier blind spots
  #307 and #339 were also closed.
- Sky130/OpenROAD `rate_gate` physical history, kept separate by
  stage and evidence status:
  - **60 MHz, attempt 7 (2027-01-02): TIMING PASS**, worst slack
    +0.06289 ns (`max_ss`), all 9 corners setup/hold PASS,
    file-proven (`results.json` artifact; Evidence Graph hash
    `48521455`, diff `42154fbe`); Magic DRC 0, KLayout DRC 0,
    antenna 0, LVS 0 — each reported separately; route DRC
    385 / 175 / 157 / 10 / 0 by iteration, final 0; GDS 3,159,200 bytes,
    SHA `ff57c78b…`.
  - Earlier file-proven failures remain on the record: 100 MHz
    WNS -4.41 ns and ~69 MHz WNS -1.37 ns, both TIMING_FAIL at SS.
    They are history, not the current 60 MHz verdict.
  - **rv32 @ 50 MHz: PENDING / NOT_CAPTURED.** Colab disconnected
    twice on 2027-01-02 before any verdict; no metrics were captured.
    No timing, DRC, LVS, or sign-off claim is made for rv32 until a
    captured, file-proven run exists.
- A local infrastructure layer (engine, API, payments-ready code)
  exists and is tested locally, but it is **not deployed** as the
  paid product yet.

## Sample walkthrough

Historical failing constraint (rate_gate ~69 MHz, WNS -1.37 ns,
file-proven) → mutation blind-spot discovery → ranked root-cause
hypotheses → auditable **proposed** repair diff
(`PROPOSED_NOT_APPLIED`, verdict stays NOT YET JUDGED) → diffed
ledger proof: before/after SHA-256 hashes, only `proposed_repairs`
changed, no measured number changed, no PASS created by the
walkthrough itself. Export: `/walkthrough.json`.

The walkthrough is a Layer 1 triage demonstration. The 60 MHz
attempt-7 PASS above comes from the captured physical run and its
`results.json` artifact, not from the walkthrough.

## What does not work / is not claimed yet

- The hosted Render app is a **preview / triage engine**: spec seal,
  architecture/RTL sketch, named attack checks, and ledger triage.
  It is not the full paid product, and it does not run in-app
  place-and-route, timing, DRC, or LVS sign-off for a customer's
  design.
- The `rate_gate` 60 MHz PASS closes that block at that target. It
  is not full-chip sign-off, not foundry sign-off, and not proof
  that any other block — including rv32 @ 50 MHz (PENDING /
  NOT_CAPTURED, no claim) — passes.
- Verdicts are `READY FOR ENGINEER REVIEW` or `NOT YET JUDGED` —
  never a silicon-proof claim.
- Internal suites (687/687 and 975/975) are non-ratified. No
  official ratified architecture suite has been run yet.
- Mutation testing stands at 379/396 (95.71%), #357 killed
  2027-01-02, 17 equivalent-in-simulation survivors, 0 real; it is
  not a claim of complete fault coverage.
- No customer bake-off has happened yet, so no faster/cheaper claim
  against an incumbent flow is made.
- Payments are not configured in the live preview, so it cannot
  charge customers yet.
- Free-host accounts/runs can reset when the instance restarts;
  download the run brief to keep a record.

## Looking for first testers

We are looking for small RISC-V, FPGA/ASIC, or university tape-out
teams willing to test one RTL block and give blunt feedback on
whether the checks catch anything useful. Free feedback call first;
a small paid pilot only if the test earns it.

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
(boolean), `source_sha` (sha256 of the recorded source artifact for
file-proven rows — for the 60 MHz attempt-7 row, the
`results.json` artifact sha256 `07ad1183…`, with the GDS sha256
`ff57c78b…` recorded separately as `gds_sha256`; explicit
`null` + `source_sha_status: UNVERIFIED` + reason otherwise — never
invented), and `route_stage` distinguishing `iter0` from the final
iteration. The 60 MHz attempt-7 row is file-proven by its
`results.json` artifact (Evidence Graph hash `48521455`, diff
`42154fbe`; GDS SHA `ff57c78b…`). rv32 @ 50 MHz remains
PENDING / NOT_CAPTURED, `file_proven: false`, with no source SHA claimed
until a captured run exists. Magic DRC, KLayout DRC, antenna, LVS
and route DRC are always separate fields; a flattened `drc` field
fails `validate_export_schema`. Guard tests fail if UI/API code
flattens those fields into a single 0 or makes a claim without file
proof. The walkthrough is strictly Layer 1 triage:
`human_sign_off_required: true`, `layer2_claim: false`, separate
from Layer 2 autonomous physical claims. The Netlify website
`/results` page (https://vanguardcoherent.netlify.app/results)
shows the 60 MHz PASS live and is the public results surface linked
from this README.

---

Thabo Frank / Vanguard Coherent Systems
