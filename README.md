# Chip Council app

Vanguard Coherent Systems — Vanguard Intelligence.

Phone-usable web app: sign up / log in, type a chip idea, watch it go
**Seal → Design → Attack → Verdict**, keep your run history, download a
run brief, and view the honest proof ledger.

## Honest boundary
The hosted app runs the **preview engine**: spec seal (SHA-256),
architecture + RTL sketch generation, and named attack checks.
It does **not** run physical sign-off (place-and-route, timing, DRC,
LVS) in-app. Verdicts are `READY FOR ENGINEER REVIEW` or
`NOT YET JUDGED` — never a silicon proof claim. The Proof tab shows
the real measured physical rows (rate_gate Sky130 timing FAILs,
Magic/KLayout DRC 0, LVS 0, GDS present, rv32 pending) and the
non-ratified internal suites (687/687 · 177 cases, 975/975 · 282).

## Run / deploy (Render free tier, $0)
- No dependencies: Python 3 standard library only.
- Start command: `python app.py` (honours `PORT`).
- Health check: `/health`.
- Accounts/runs persist to `data.json` (override with `DATA_FILE`)
  when the filesystem allows; on free ephemeral hosting they reset
  when the instance restarts. Passwords are PBKDF2-hashed.
- Push `app.py`, `ledger.json`, `README.md`, `render.yaml` to the
  `chip-council-demo` repo; Render auto-deploys.

## Test
`python3 test_app.py` — end-to-end auth + design + verdict + history.
