#!/usr/bin/env python3
"""Parser-guard + walkthrough tests. Run: python3 test_triage.py"""
import json
import os

import triage

HERE = os.path.dirname(os.path.abspath(__file__))
LEDGER = json.load(open(os.path.join(HERE, "ledger.json"), encoding="utf-8"))
rows = [triage.normalize_row(r) for r in LEDGER["rate_gate"]]
by_mhz = {r["mhz"]: r for r in rows}

# separated DRC fields, exact truth table
assert by_mhz[100]["route_drc_iter0"] == 642
assert by_mhz[100]["route_drc_final_status"] == "UNVERIFIED"
assert by_mhz[69]["route_drc_iter0"] == 553
assert by_mhz[69]["route_drc_final"] == 0
assert by_mhz[69]["route_drc_final_iteration"] == 4
assert by_mhz[60]["status"] == "TIMING_PASS" and by_mhz[60]["attempt"] == 7
assert by_mhz[60]["wns_ns"] == 0.06289 and by_mhz[60]["tns_ns"] == 0
assert by_mhz[60]["evidence_status"] == "FILE_PROVEN"
assert by_mhz[60]["route_drc_iter0"] == 385
assert by_mhz[60]["route_drc_by_iteration"] == [385, 175, 157, 10, 0]
assert by_mhz[60]["route_drc_final"] == 0
assert by_mhz[60]["route_drc_final_iteration"] == 4
assert by_mhz[60]["route_drc_final_status"] == "MEASURED"
assert by_mhz[60]["antenna"] == 0
assert by_mhz[60]["gds_bytes"] == 3159200
assert by_mhz[60]["gds_sha256"].startswith("ff57c78b")
assert all(r["magic_drc"] == 0 and r["klayout_drc"] == 0 and r["lvs"] == 0
           for r in rows)

g = triage.guard_rows(rows)
assert g["non_monotonic_wns"] is False
assert g["blocked_claims"]["flat_drc_zero"] is True
assert g["blocked_claims"]["fmax"] is True
assert g["blocked_claims"]["timing_pass"] is True
assert g["blocked_claims"]["route_clean_all_runs"] is True
codes = {f["code"] for f in g["flags"]}
assert {"ROUTE_ITER0_NONZERO", "ROUTE_FINAL_UNVERIFIED",
        "TIMING_FAIL"} <= codes
assert "REPORTED_NOT_FILE_PROVEN" not in codes
assert "NON_MONOTONIC_WNS" not in codes

# dangerous claim strings blocked; honest wording allowed
assert triage.guard_claim_text("DRC 0, fmax 69 MHz, timing pass",
                               rows)["allowed"] is False
assert triage.guard_claim_text(
    "Magic DRC 0, KLayout DRC 0, LVS 0; route iter0 553, final iter4 0; "
    "timing FAIL", rows)["allowed"] is True

# log parser: iter0 vs final kept apart, absence never becomes 0
parsed = triage.parse_physical_log(
    "rate_gate 69 MHz WNS -1.37 ns TNS -9.5 ns Magic DRC 0 "
    "KLayout DRC 0 LVS 0 route__drc_errors iter0: 553 iter4: 0 GDS present")
assert parsed["route_drc_iter0"] == 553 and parsed["route_drc_final"] == 0
assert parsed["route_drc_final_iteration"] == 4
empty = triage.parse_physical_log("no metrics here")
assert empty["magic_drc"] is None and empty["route_drc_final"] is None
assert empty["route_drc_final_status"] == "UNVERIFIED"

# payload: core/layers/rv32/mutation/metadata
p = triage.triage_payload(LEDGER)
assert "autonomous chip designer" in p["product_core"]
assert "layer_1_paid_wedge" in p["layers"] and "layer_2_giant" in p["layers"]
assert p["rv32"]["status"] == "PENDING / NOT_CAPTURED"
assert p["mutation"]["score"] == "379/396"
assert p["mutation"]["real_blind_spots"] == 0
assert p["mutation"]["blind_spots"] == []
assert p["metadata"]["app_commit"] == "622c4fe"
assert p["metadata"]["readme_commit"] == "9832730"
assert "roadmap target only" in p["company_note"]

# walkthrough: proposed only, diffed ledger changes nothing measured
w = p["walkthrough"]
assert w["step_1_failing_constraint"]["mhz"] == 69
assert w["step_1_failing_constraint"]["evidence_status"] == "FILE_PROVEN"
assert len(w["step_3_ranked_root_cause_hypotheses"]) == 4
diff = w["step_4_proposed_repair_diff"]
assert diff["status"] == "PROPOSED_NOT_APPLIED"
assert "NOT YET JUDGED" in diff["verdict_after_proposal"]
proof = w["step_5_diffed_ledger_proof"]
assert proof["before_sha256"] != proof["after_sha256"]
assert proof["changed_keys"] == ["proposed_repairs"]
assert "rate_gate" in proof["unchanged"]

# --- Schema & Provenance Lock ---
assert by_mhz[100]["file_proven"] is True
assert by_mhz[100]["source_sha"].startswith("ef2545cc")
assert by_mhz[100]["route_stage"] == {
    "iter0": 642, "final_iteration": None, "final": None,
    "final_status": "UNVERIFIED"}
assert by_mhz[69]["file_proven"] is True
assert by_mhz[69]["source_sha"].startswith("8c7b0898")
assert by_mhz[69]["route_stage"]["iter0"] == 553
assert by_mhz[69]["route_stage"]["final"] == 0
assert by_mhz[69]["route_stage"]["final_iteration"] == 4
assert by_mhz[60]["file_proven"] is True
assert by_mhz[60]["source_sha"].startswith("07ad1183")
assert by_mhz[60]["source_sha_status"] == "MEASURED"
assert by_mhz[60]["route_stage"] == {
    "iter0": 385, "final_iteration": 4, "final": 0,
    "final_status": "MEASURED"}
assert triage.PENDING_RV32["file_proven"] is False
assert triage.PENDING_RV32["source_sha"] is None
assert triage.PENDING_RV32["route_stage"]["final_status"] == "NOT_CAPTURED"

# every export validates; walkthrough contract labelled Layer 1
for payload in (triage.ledger_export(LEDGER), p, w):
    assert triage.validate_export_schema(payload) == [], payload
assert w["layer"] == "Layer 1 triage"
assert w["human_sign_off_required"] is True
assert w["layer2_claim"] is False
assert w["rv32"]["status"] == "PENDING / NOT_CAPTURED"
assert w["step_1_failing_constraint"]["file_proven"] is True
assert w["step_1_failing_constraint"]["route_stage"]["iter0"] == 553

# negative fixtures: guard must catch flattening + fmax computation
flat = {"rate_gate": [{"mhz": 69, "drc": 0, "file_proven": True,
                       "source_sha": None}]}
assert triage.validate_export_schema(flat), "flattened drc must fail"
bad_rv32 = {"rv32": {"status": "PASS", "file_proven": True,
                     "source_sha": "a" * 64}}
assert triage.validate_export_schema(bad_rv32), "rv32 PASS must fail"
for bad_code in ('x = {"drc": 0}',
                 "total = magic_drc + klayout_drc + lvs",
                 "drc = route_drc_iter0",
                 "fmax = 1000 / (period_ns + wns_ns)",
                 "label = 'fmax = 69 MHz'"):
    assert triage.scan_code_for_forbidden(bad_code), bad_code
assert triage.guard_claim_text("fmax 69 MHz", rows)["allowed"] is False

# CI scan: shipped UI/API code contains no forbidden pattern
for fname in ("app.py", "triage.py"):
    src = open(os.path.join(HERE, fname), encoding="utf-8").read()
    hits = triage.scan_code_for_forbidden(src)
    assert hits == [], (fname, hits)

print("TRIAGE TESTS PASS (guard, parser, layers, walkthrough, rv32 pending, "
      "schema/provenance lock, negative fixtures, code scan)")
