#!/usr/bin/env python3
"""End-to-end test: signup -> login -> design -> verdict -> history.
Run: python3 test_app.py  (uses a temp data file, no network beyond localhost)"""
import json
import os
import tempfile
import threading
import urllib.request
import urllib.error

os.environ["DATA_FILE"] = tempfile.mktemp(suffix=".json")
import app  # noqa: E402
from http.server import ThreadingHTTPServer  # noqa: E402

srv = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f"http://127.0.0.1:{port}"


def call(path, body=None, cookie=None):
    req = urllib.request.Request(
        B + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json",
                 **({"Cookie": cookie} if cookie else {})},
        method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read() or b"{}"), \
                r.headers.get("Set-Cookie", "")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}"), ""


# health + ledger + home
s, d, _ = call("/health"); assert s == 200 and d["status"] == "ok", d
s, d, _ = call("/ledger.json"); assert d["pending_rows"] == 4, d
with urllib.request.urlopen(B + "/") as r:
    html = r.read().decode()
assert "Create a chip" in html and "Vanguard Intelligence" in html
assert "autonomous chip designer run by a council" in html
assert "Layer 1" in html and "Layer 2" in html and "Triage Console" in html
s, tri, _ = call("/api/triage")
assert s == 200 and tri["mutation"]["score"] == "379/396", tri
assert tri["mutation"]["real_blind_spots"] == 0
assert tri["mutation"]["blind_spots"] == []
assert tri["rv32"]["status"] == "PENDING / NOT_CAPTURED"
assert tri["guard"]["blocked_claims"]["fmax"] is True
r60 = [r for r in tri["rate_gate"] if r["mhz"] == 60][0]
assert r60["status"] == "TIMING_PASS" and r60["attempt"] == 7
assert r60["wns_ns"] == 0.06289 and r60["tns_ns"] == 0
assert r60["evidence_status"] == "FILE_PROVEN" and r60["file_proven"] is True
assert r60["source_sha"].startswith("07ad1183")
assert r60["gds_bytes"] == 3159200 and r60["gds_sha256"].startswith("ff57c78b")
assert r60["magic_drc"] == 0 and r60["klayout_drc"] == 0
assert r60["antenna"] == 0 and r60["lvs"] == 0
assert r60["route_stage"] == {"iter0": 385, "final_iteration": 4,
                              "final": 0, "final_status": "MEASURED"}
assert r60["route_drc_final_status"] == "MEASURED"
s, wk, _ = call("/walkthrough.json")
assert wk["step_4_proposed_repair_diff"]["status"] == "PROPOSED_NOT_APPLIED"
# Schema & Provenance Lock on every JSON export
import triage as triage_mod
for payload in (d, tri, wk):
    assert triage_mod.validate_export_schema(payload) == [], payload
assert wk["layer"] == "Layer 1 triage"
assert wk["human_sign_off_required"] is True and wk["layer2_claim"] is False
assert "Layer 1 triage" in html and "human sign-off required" in html
assert "not a Layer 2 autonomous physical claim" in html
r100 = [r for r in d["rate_gate"] if r["mhz"] == 100][0]
assert r100["file_proven"] is True and r100["source_sha"].startswith("ef2545cc")
assert r100["route_stage"]["iter0"] == 642
assert d["rv32"]["status"] == "PENDING / NOT_CAPTURED"
assert d["rv32"]["file_proven"] is False and d["rv32"]["source_sha"] is None
for bad in ("ChatGPT", "Grok", "Gemini", "Muse", "GPT"):
    assert bad not in html, f"secrecy leak: {bad}"

# design requires auth
s, d, _ = call("/api/design", {"idea": "alu chip"})
assert s == 401, (s, d)

# signup, duplicate, wrong password, login
s, me, cookie = call("/api/signup", {"email": "a@b.co",
                                     "password": "password123",
                                     "name": "Tester"})
assert s == 200 and me["email"] == "a@b.co" and "cc_session=" in cookie, me
cookie = cookie.split(";")[0]
s, d, _ = call("/api/signup", {"email": "a@b.co", "password": "password123"})
assert s == 400, d
s, d, _ = call("/api/login", {"email": "a@b.co", "password": "wrongwrong"})
assert s == 400, d
s, me2, _ = call("/api/me", cookie=cookie)
assert s == 200 and me2["name"] == "Tester", me2

# complete spec -> ready for review, seal + RTL present
s, run, _ = call("/api/design", {"idea":
    "32-bit AI accelerator chip, 50 MHz, SPI interface, async reset, "
    "under 100 mW, test: matrix multiply accuracy must pass"}, cookie)
assert s == 200, run
assert run["verdict"] == "READY FOR ENGINEER REVIEW", run["holes"]
assert len(run["seal"]) == 64 and "module" in run["rtl_sketch"]
assert run["spec"]["kind"] == "ai" and "owner" not in run

# vague fast spec -> holes named, NOT YET JUDGED, timing flagged
s, run2, _ = call("/api/design", {"idea": "fast cpu chip 2 GHz"}, cookie)
assert run2["verdict"] == "NOT YET JUDGED" and len(run2["holes"]) >= 3, run2
assert any("Clock" in h for h in run2["holes"])

# history + download + logout
s, d, _ = call("/api/runs", cookie=cookie)
assert len(d["runs"]) == 2, d
s, d, _ = call(f"/api/runs/{run['id']}/download", cookie=cookie)
assert s == 200 and d["id"] == run["id"]
s, d, _ = call("/api/logout", {}, cookie)
s, d, _ = call("/api/me", cookie=cookie)
assert s == 401, d

srv.shutdown()
print("ALL TESTS PASS (health, ledger, secrecy, auth, design, verdict, history)")
