import json,os
from http.server import BaseHTTPRequestHandler,HTTPServer
LEDGER=json.load(open(os.path.join(os.path.dirname(__file__),"ledger.json")))
HTML="""<!doctype html><title>Chip Council Console</title><style>body{font-family:system-ui;background:#05070d;color:#e8edf7;max-width:900px;margin:40px auto;padding:20px}table{width:100%;border-collapse:collapse}td,th{border:1px solid #26324d;padding:8px;text-align:left}a{color:#5ea8ff}.fail{color:#ff7a7a}.pass{color:#7dff9a}</style>
<h1>Chip Council — Proof Console</h1><p>Vanguard Intelligence · Read-only ledger · Non-ratified internal suites</p>
<p>Commit: b652f5d · 2026-12-31 · Sky130A / SS corner · <a href="/ledger.json">Download JSON</a> · <a href="https://vanguardcoherent.netlify.app/results">Results ledger</a></p>
<h2>Internal suites</h2><table><tr><th>Suite</th><th>Checks</th><th>Cases</th><th>Status</th></tr>
<tr><td>Arch Directed</td><td>687/687</td><td>177</td><td class=pass>PASS (INTERNAL)</td></tr>
<tr><td>Compliance2</td><td>975/975</td><td>282</td><td class=pass>PASS (INTERNAL)</td></tr>
<tr><td>Official Ratified / Sign-Off / Bake-Off / rv32</td><td colspan=2>—</td><td>PENDING (4 rows)</td></tr></table>
<h2>rate_gate physical (Sky130, SS)</h2><table><tr><th>MHz</th><th>WNS ns</th><th>TNS ns</th><th>Magic/KLayout DRC</th><th>Route DRC iter0</th><th>LVS</th><th>GDS</th><th>Core µm²</th><th>Status</th></tr>
<tr><td>100</td><td>-4.41</td><td>-133.38</td><td>0/0</td><td>642</td><td>0</td><td>yes</td><td>16407</td><td class=fail>TIMING_FAIL</td></tr>
<tr><td>69</td><td>-1.37</td><td>—</td><td>0/0</td><td>553 (final 0)</td><td>0</td><td>yes</td><td>16407</td><td class=fail>TIMING_FAIL</td></tr>
<tr><td>60</td><td>-1.58</td><td>-34.58</td><td>0/0</td><td>657</td><td>0</td><td>yes</td><td>16407</td><td class=fail>TIMING_FAIL</td></tr></table>
<p>Non-monotonic timing — no fmax claim until worst path inspected. rv32 @50MHz PENDING.</p>
<h2>Sample walkthrough</h2><ol><li>Spec sealed → contract checks run</li><li>Mutation attack: 285/300 caught, 3 blind spots named (#267/#279/#283)</li><li>Verdict: NOT YET JUDGED where holes remain — holes named, not hidden</li></ol>
<p><a href="/health">/health</a></p>"""
class H(BaseHTTPRequestHandler):
 def do_GET(self):
  if self.path=="/health": b=b'{"status":"ok","service":"chip-council-demo"}'; t="application/json"
  elif self.path=="/ledger.json": b=json.dumps(LEDGER,indent=2).encode(); t="application/json"
  else: b=HTML.encode(); t="text/html"
  self.send_response(200);self.send_header("Content-Type",t);self.send_header("Content-Length",str(len(b)));self.end_headers();self.wfile.write(b)
 def log_message(self,*a): pass
if __name__=="__main__": HTTPServer(("0.0.0.0",int(os.environ.get("PORT",10000))),H).serve_forever()
