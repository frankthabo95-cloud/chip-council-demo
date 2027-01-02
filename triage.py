#!/usr/bin/env python3
"""Layer 1 triage/audit guard for Chip Council.

Core product (locked 2026-12-16): autonomous chip designer run by a
council — idea/spec in, design, attack, verify, repair, tools judge
truth, proof/GDS out. This module is an added audit layer only; it
never shrinks Chip Council to triage-only and never invents a PASS.

Truth rules enforced here:
- Magic DRC, KLayout DRC, LVS, route DRC iter0 and route DRC final
  iteration are separate fields, never collapsed into a flat "DRC 0".
- A reported-but-not-file-proven run stays REPORTED_NOT_FILE_PROVEN
  with final-iteration route DRC UNVERIFIED.
- Non-monotonic WNS across clock targets blocks any fmax claim.
- rv32 stays PENDING / NOT_CAPTURED until a captured verdict exists.
Public wording: Vanguard Intelligence only.
"""
import copy
import hashlib
import json
import re

SCHEMA_VERSION = "results-provenance/1"
PENDING_RV32 = {
    "name": "rv32 @ 50 MHz", "mhz": 50,
    "status": "PENDING / NOT_CAPTURED",
    "evidence_status": "NOT_CAPTURED",
    "file_proven": False,
    "source_sha": None,
    "source_sha_status": "UNVERIFIED",
    "source_sha_reason": "no captured rv32 run; Colab disconnected "
                         "twice on 2027-01-02 before verdict, no metrics captured",
    "route_stage": {"iter0": None, "final_iteration": None,
                    "final": None, "final_status": "NOT_CAPTURED"},
    "magic_drc": None, "klayout_drc": None, "lvs": None,
    "route_drc_iter0": None, "route_drc_final": None,
    "route_drc_final_iteration": None,
    "route_drc_final_status": "NOT_CAPTURED",
}
WALKTHROUGH_CONTRACT = {
    "layer": "Layer 1 triage",
    "human_sign_off_required": True,
    "layer2_claim": False,
    "separation": "Layer 1 triage/audit only; not a Layer 2 autonomous "
                  "physical sign-off claim. Human sign-off required.",
}


def _num(pattern, text):
    m = re.search(pattern, text, re.I)
    return float(m.group(1)) if m else None


def _int(pattern, text):
    v = _num(pattern, text)
    return int(v) if v is not None else None


def parse_physical_log(text):
    """Parse one physical-run log/metrics dump into separated fields.

    Unknown fields stay None/UNVERIFIED — absence is never read as 0.
    """
    text = text or ""
    route_iters = {}
    for it, val in re.findall(
            r"route(?:__drc_errors|_drc)?[^\n]{0,40}?iter(?:ation)?\s*(\d+)"
            r"[^\d\n]{0,20}(\d+)", text, re.I):
        route_iters[int(it)] = int(val)
    for it, val in re.findall(r"iter(?:ation)?\s*(\d+)\s*[:=]\s*(\d+)",
                              text, re.I):
        route_iters.setdefault(int(it), int(val))
    final_iter = max(route_iters) if route_iters else None
    return {
        "mhz": _num(r"(\d+(?:\.\d+)?)\s*MHz", text),
        "wns_ns": _num(r"WNS[^\-\d\n]{0,20}(-?\d+(?:\.\d+)?)\s*ns", text),
        "tns_ns": _num(r"TNS[^\-\d\n]{0,20}(-?\d+(?:\.\d+)?)\s*ns", text),
        "magic_drc": _int(r"Magic(?:\s+DRC)?[^\d\n]{0,20}(\d+)", text),
        "klayout_drc": _int(r"KLayout(?:\s+DRC)?[^\d\n]{0,20}(\d+)", text),
        "lvs": _int(r"LVS[^\d\n]{0,20}(\d+)", text),
        "route_drc_by_iteration": {str(k): route_iters[k]
                                   for k in sorted(route_iters)},
        "route_drc_iter0": route_iters.get(0),
        "route_drc_final_iteration": final_iter,
        "route_drc_final": (route_iters[final_iter]
                            if final_iter is not None else None),
        "route_drc_final_status": ("MEASURED" if final_iter is not None
                                   else "UNVERIFIED"),
        "gds_present": bool(re.search(r"GDS[^\n]{0,30}(present|yes|\.gds)",
                                      text, re.I)),
    }


def normalize_row(row):
    """Return a row with separated DRC fields + explicit evidence state."""
    r = dict(row)
    r.setdefault("evidence_status", "FILE_PROVEN")
    if "route_drc_final" not in r:
        final = r.get("route_drc_final_iter4")
        r["route_drc_final"] = final
        r["route_drc_final_iteration"] = 4 if final is not None else None
    r["route_drc_final_status"] = (
        "MEASURED" if r.get("route_drc_final") is not None else "UNVERIFIED")
    if r["evidence_status"] == "REPORTED_NOT_FILE_PROVEN":
        # A reported run can never supply a verified final iteration.
        r["route_drc_final"] = None
        r["route_drc_final_iteration"] = None
        r["route_drc_final_status"] = "UNVERIFIED"
    # Schema & Provenance Lock: every physical row, every export.
    r["file_proven"] = r["evidence_status"] == "FILE_PROVEN"
    if not r["file_proven"]:
        r["source_sha"] = None
        r["source_sha_status"] = "UNVERIFIED"
        r.setdefault("source_sha_reason",
                     "reported run not in workspace files; no source "
                     "artifact SHA is claimed")
    else:
        r.setdefault("source_sha", None)
        r["source_sha_status"] = ("MEASURED" if r["source_sha"]
                                  else "UNVERIFIED")
        if not r["source_sha"]:
            r.setdefault("source_sha_reason",
                         "file-proven row without a recorded source SHA")
    r["route_stage"] = {
        "iter0": r.get("route_drc_iter0"),
        "final_iteration": r.get("route_drc_final_iteration"),
        "final": r.get("route_drc_final"),
        "final_status": r["route_drc_final_status"],
    }
    r["drc_fields_separate"] = True
    return r


def guard_rows(rows):
    """Flag claim hazards. Returns flags + which claims are blocked."""
    rows = [normalize_row(r) for r in rows]
    flags = []
    for r in rows:
        tag = f"{r.get('mhz')}MHz"
        if (r.get("route_drc_iter0") or 0) > 0:
            flags.append({"code": "ROUTE_ITER0_NONZERO", "row": tag,
                          "detail": f"route DRC iter0={r['route_drc_iter0']} "
                                    "must stay separate from Magic/KLayout/LVS"})
        if r["route_drc_final_status"] == "UNVERIFIED":
            flags.append({"code": "ROUTE_FINAL_UNVERIFIED", "row": tag,
                          "detail": "final-iteration route DRC UNVERIFIED; "
                                    "do not claim route-clean"})
        if r["evidence_status"] == "REPORTED_NOT_FILE_PROVEN":
            flags.append({"code": "REPORTED_NOT_FILE_PROVEN", "row": tag,
                          "detail": "reported run is not in workspace files; "
                                    "not a verified baseline"})
        if r.get("wns_ns") is not None and r["wns_ns"] < 0:
            flags.append({"code": "TIMING_FAIL", "row": tag,
                          "detail": f"WNS {r['wns_ns']} ns at SS corner"})
    # Monotonicity: relaxing the clock (lower MHz) must not worsen WNS.
    timed = sorted([r for r in rows if r.get("wns_ns") is not None],
                   key=lambda r: -r["mhz"])
    non_monotonic = any(b["wns_ns"] < a["wns_ns"]
                        for a, b in zip(timed, timed[1:]))
    if non_monotonic:
        flags.append({"code": "NON_MONOTONIC_WNS", "row": "rate_gate",
                      "detail": "WNS worsens as clock relaxes; runs are not "
                                "a clean progression — inspect worst path"})
    any_timing_fail = any(r.get("wns_ns") is not None and r["wns_ns"] < 0
                          for r in rows)
    return {
        "flags": flags,
        "non_monotonic_wns": non_monotonic,
        "blocked_claims": {
            "flat_drc_zero": True,  # route fields exist; flat 0 always hides them
            "fmax": bool(non_monotonic or any_timing_fail),
            "timing_pass": any_timing_fail,
            "route_clean_all_runs": any(
                r["route_drc_final_status"] == "UNVERIFIED" or
                (r.get("route_drc_final") or 0) > 0 for r in rows),
        },
        "allowed_wording": (
            "Magic DRC 0, KLayout DRC 0, LVS 0 where measured; route DRC "
            "reported by iteration; timing FAIL where WNS < 0."),
    }


def guard_claim_text(text, rows):
    """Block dangerous claim strings against the guarded rows."""
    g = guard_rows(rows)
    t = (text or "").lower()
    blocked = []
    if re.search(r"\bdrc\s*(=|:)?\s*0\b", t) and "magic" not in t:
        blocked.append("flat_drc_zero")
    if "fmax" in t and g["blocked_claims"]["fmax"]:
        blocked.append("fmax")
    if re.search(r"timing\s+(pass|closed|clean)", t) and \
            g["blocked_claims"]["timing_pass"]:
        blocked.append("timing_pass")
    return {"allowed": not blocked, "blocked": blocked, "guard": g}


def validate_export_schema(payload):
    """Fail-closed schema check for any /results JSON export.

    Returns a list of errors (empty = valid). Catches flattened DRC,
    missing provenance, and any rv32 state other than the hard-coded
    PENDING / NOT_CAPTURED.
    """
    errors = []
    rows = []
    if isinstance(payload, dict):
        rows = payload.get("rate_gate") or payload.get("physical_rows") or []
        step = payload.get("step_1_failing_constraint")
        if step:
            rows = rows + [step]
        rv32 = payload.get("rv32")
        if rv32 is not None:
            if rv32.get("status") != "PENDING / NOT_CAPTURED":
                errors.append("rv32 status must be PENDING / NOT_CAPTURED")
            if rv32.get("file_proven") is not False:
                errors.append("rv32 file_proven must be false")
            if rv32.get("source_sha") is not None:
                errors.append("rv32 source_sha must be null")
    for r in rows:
        tag = f"{r.get('mhz')}MHz"
        if "drc" in r:
            errors.append(f"{tag}: flattened 'drc' field is forbidden; "
                          "Magic/KLayout/LVS/route stay separate")
        if not isinstance(r.get("file_proven"), bool):
            errors.append(f"{tag}: file_proven must be boolean")
        if "source_sha" not in r:
            errors.append(f"{tag}: source_sha missing")
        elif r["source_sha"] is None and not r.get("source_sha_reason"):
            errors.append(f"{tag}: null source_sha needs a reason")
        elif r["source_sha"] is not None and \
                not re.fullmatch(r"[0-9a-f]{64}", str(r["source_sha"])):
            errors.append(f"{tag}: source_sha must be a sha256 hex string")
        stage = r.get("route_stage")
        if not isinstance(stage, dict) or \
                not {"iter0", "final_iteration", "final",
                     "final_status"} <= set(stage):
            errors.append(f"{tag}: route_stage must distinguish iter0 "
                          "vs final iteration")
        for field in ("magic_drc", "klayout_drc", "lvs",
                      "route_drc_iter0"):
            if field not in r:
                errors.append(f"{tag}: {field} missing (separate field)")
        if r.get("file_proven") is False and r.get("source_sha"):
            errors.append(f"{tag}: not file-proven but claims source_sha")
    return errors


_FORBIDDEN_CODE_PATTERNS = [
    ("flattened_drc_field",
     re.compile(r"""["']drc["']\s*[:=]\s*0\b""")),
    ("flattened_drc_sum",
     re.compile(r"(magic_drc|klayout_drc|route_drc\w*|\blvs\b)\s*\+\s*"
                r"(magic_drc|klayout_drc|route_drc\w*|\blvs\b)")),
    ("flattened_drc_assign",
     re.compile(r"\bdrc\w*\s*=\s*(magic_drc|klayout_drc|route_drc\w*|lvs)\b")),
    ("fmax_computation",
     re.compile(r"fmax\w*\s*[:=]\s*[\d(]|1000(?:\.0)?\s*/\s*\([^)]*wns|"
                r"1(?:\.0)?\s*/\s*\([^)]*(period|wns)", re.I)),
    ("fmax_claim",
     re.compile(r"fmax\s*(=|:|is|of|~|≈)\s*\d", re.I)),
]


def scan_code_for_forbidden(source_text):
    """CI guard: UI/API code must not flatten DRC or compute fmax.

    Mentioning that fmax/flat-DRC claims are blocked is fine; computing
    or claiming them is not.
    """
    hits = []
    for name, pattern in _FORBIDDEN_CODE_PATTERNS:
        for m in pattern.finditer(source_text or ""):
            hits.append({"code": name, "match": m.group(0)[:80]})
    return hits


def _hash(obj):
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True).encode()).hexdigest()


def build_walkthrough(ledger):
    """One auditable sample: fail -> blind spot -> hypotheses -> diff.

    The repair is PROPOSED only: not applied, not a pass. The after
    ledger differs from before solely by that labelled proposal entry.
    """
    rows = [normalize_row(r) for r in ledger.get("rate_gate", [])]
    failing = next((r for r in rows if r.get("mhz") == 69), rows[0] if rows else {})
    mutation = ledger.get("mutation", {})
    blind = mutation.get("blind_spots", [])
    before = {"suites": ledger.get("suites", []), "mutation": mutation,
              "rate_gate": rows, "rv32": PENDING_RV32}
    proposal = {
        "status": "PROPOSED_NOT_APPLIED",
        "title": "Pipeline the rate_gate critical path + close checker blind spots",
        "diff": (
            "--- a/designs/rate_gate/rate_gate.v\n"
            "+++ b/designs/rate_gate/rate_gate.v (PROPOSED)\n"
            "@@ critical path @@\n"
            "-  assign verdict = count_q >= threshold_q;  // combinational tail\n"
            "+  reg verdict_q;  // PROPOSED pipeline register, +1 cycle latency\n"
            "+  always @(posedge clk) verdict_q <= (count_q >= threshold_q);\n"
            "--- a/checks/targeted_checks.py\n"
            "+++ b/checks/targeted_checks.py (PROPOSED)\n"
            "+  check_mcounteren_reset_value()   # blind spot #307\n"
            "+  check_rem_remu_remainder_sign()  # blind spot #339\n"),
        "rerun_criteria": [
            "WNS >= 0 and TNS = 0 at SS corner on a captured run",
            "Magic/KLayout/LVS and route iter0/final reported separately",
            "targeted checks kill #307 and #339 or they stay named open",
            "rv32 remains PENDING / NOT_CAPTURED until captured",
        ],
        "verdict_after_proposal": "NOT YET JUDGED — proposal is not a pass",
    }
    after = copy.deepcopy(before)
    after["proposed_repairs"] = [proposal]
    return {
        "sample": True,
        "schema_version": SCHEMA_VERSION,
        **WALKTHROUGH_CONTRACT,
        "rv32": PENDING_RV32,
        "step_1_failing_constraint": {
            "design": "rate_gate", "mhz": failing.get("mhz"),
            "wns_ns": failing.get("wns_ns"), "tns_ns": failing.get("tns_ns"),
            "corner": "SS", "status": failing.get("status"),
            "evidence_status": failing.get("evidence_status"),
            "file_proven": failing.get("file_proven"),
            "source_sha": failing.get("source_sha"),
            "source_sha_status": failing.get("source_sha_status"),
            "route_stage": failing.get("route_stage"),
            "route_drc_iter0": failing.get("route_drc_iter0"),
            "route_drc_final": failing.get("route_drc_final"),
            "route_drc_final_status": failing.get("route_drc_final_status"),
            "magic_drc": failing.get("magic_drc"),
            "klayout_drc": failing.get("klayout_drc"),
            "lvs": failing.get("lvs"), "gds_present": failing.get("gds"),
            "core_area_um2": failing.get("core_area_um2")},
        "step_2_mutation_blind_spots": {
            "score": mutation.get("score", "379/396"),
            "blind_spots_open": blind,
            "meaning": ("no real blind spots open in current set; "
                        "17 equivalent-in-simulation survivors remain"
                        if not blind else
                        "checker can miss these faults today; any repair "
                        "touching them is unverified until targeted checks land")},
        "step_3_ranked_root_cause_hypotheses": [
            {"rank": 1, "hypothesis": "logic depth on the critical path "
             "(combinational tail after the counter compare)",
             "evidence": "WNS -1.37 ns at ~69 MHz SS while TT passed; "
                         "worst path not yet inspected"},
            {"rank": 2, "hypothesis": "routing congestion inflating delay",
             "evidence": "route DRC iter0 553 converging to final iter4 0"},
            {"rank": 3, "hypothesis": "constraint budget (uncertainty/IO "
             "delays) eating slack at SS",
             "evidence": "SDC uncertainty + 20% IO delays; untested lever"},
            {"rank": 4, "hypothesis": "checker blind spots #307/#339 hide "
             "a functional fault behind the timing fail",
             "evidence": "historical sample at ~69 MHz; current mutation "
                         + mutation.get("score", "379/396")
                         + ", 0 real blind spots open"}],
        "step_4_proposed_repair_diff": proposal,
        "step_5_diffed_ledger_proof": {
            "before_sha256": _hash(before), "after_sha256": _hash(after),
            "changed_keys": ["proposed_repairs"],
            "unchanged": ["suites", "mutation", "rate_gate", "rv32"],
            "note": "after = before + labelled proposal only; no measured "
                    "number changed, no PASS created"},
    }


def ledger_export(ledger):
    """The /ledger.json export: same fixture, provenance-locked rows."""
    out = copy.deepcopy(ledger)
    out["schema_version"] = SCHEMA_VERSION
    out["rate_gate"] = [normalize_row(r) for r in ledger.get("rate_gate", [])]
    out["physical_rows"] = out["rate_gate"]
    out["rv32"] = PENDING_RV32
    for suite in out.get("suites", []):
        if suite.get("name", "").startswith("rv32"):
            suite.update({k: PENDING_RV32[k] for k in
                          ("status", "evidence_status", "file_proven",
                           "source_sha", "source_sha_status",
                           "source_sha_reason", "route_stage")})
    errors = validate_export_schema(out)
    out["schema_errors"] = errors
    return out


def triage_payload(ledger):
    rows = [normalize_row(r) for r in ledger.get("rate_gate", [])]
    return {
        "product_core": ("Chip Council (original 2026-12-16 plan): "
                         "autonomous chip designer run by a council — "
                         "idea/spec in, design, attack, verify, repair, "
                         "tools judge truth, proof/GDS out."),
        "layers": {
            "layer_1_paid_wedge": ("Added layer: spec-to-verification "
                                   "triage, mutation blind-spot discovery, "
                                   "ledger-backed verdicts, human sign-off."),
            "layer_2_giant": ("Experimental: autonomous physical "
                              "infrastructure, council attack/repair loops, "
                              "reproducible benchmarks. Not a sign-off claim."),
        },
        "schema_version": SCHEMA_VERSION,
        "classification": ledger.get("classification"),
        "source": ledger.get("source"),
        "metadata": ledger.get("metadata", {}),
        "suites": ledger.get("suites", []),
        "mutation": ledger.get("mutation", {}),
        "pending_rows": ledger.get("pending_rows"),
        "rv32": PENDING_RV32,
        "rate_gate": rows,
        "guard": guard_rows(rows),
        "walkthrough": build_walkthrough(ledger),
        "company_note": ("Delaware C-Corp is a roadmap target only; no "
                         "incorporation, title, customer, or logo claim."),
    }
