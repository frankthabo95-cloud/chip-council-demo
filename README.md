# Chip Council

Vanguard Coherent Systems — Vanguard Intelligence.

Chip Council is being built as spec-to-verification infrastructure for chip teams: seal the specification, design against it, attack the result, repair what fails, and publish a verdict with the holes named. Human sign-off stays with the customer.

Public results ledger: https://vanguardcoherent.netlify.app/results

Live preview app: https://chip-council-demo.onrender.com

## What works today

- Phone-usable preview app: sign up / log in, type a chip idea, run **Seal → Design → Attack → Verdict**, keep run history, and download a run brief.
- Internal verification suites, **non-ratified and not official compliance**: Arch Directed **687/687** across 177 cases; Compliance2 **975/975** across 282 cases.
- Planted-fault (mutation) testing: **329/348** caught, with real blind spots **#307** and **#339** still open and named internally.
- Sky130/OpenROAD physical pipeline runs on our `rate_gate` block: GDS produced, Magic DRC 0, KLayout DRC 0, LVS 0, antenna 0. Timing **failed** at 100 MHz and at about 69 MHz at the SS corner; route DRC is reported separately from Magic/KLayout DRC. The rv32 physical run is still pending.
- A local infrastructure layer (engine, API, payments-ready code) exists and is tested locally, but it is **not deployed** as the paid product yet.

## What does not work / is not claimed yet

- The hosted app is a **preview engine**: spec seal, architecture/RTL sketch, and named attack checks. It does not run in-app place-and-route, timing, DRC, or LVS sign-off.
- Verdicts are `READY FOR ENGINEER REVIEW` or `NOT YET JUDGED` — never a silicon-proof claim.
- No official ratified architecture suite has been run yet.
- No customer bake-off has happened yet, so no faster/cheaper claim against an incumbent flow is made.
- Payments are not configured in the live preview, so it cannot charge customers yet.
- Free-host accounts/runs can reset when the instance restarts; download the run brief to keep a record.

## Looking for first testers

We are looking for two small RISC-V, FPGA/ASIC, or university tape-out teams willing to test one RTL block and give blunt feedback on whether the checks catch anything useful. Free feedback call first; a small paid pilot only if the test earns it.

Contact: vanguardcoherent@gmail.com

## Run / deploy (Render free tier, $0)

- No dependencies: Python 3 standard library only.
- Start command: `python app.py` (honours `PORT`).
- Health check: `/health`.
- Accounts/runs persist to `data.json` (override with `DATA_FILE`) when the filesystem allows; passwords are PBKDF2-hashed.

## Test

`python3 test_app.py` — end-to-end auth + design + verdict + history.
