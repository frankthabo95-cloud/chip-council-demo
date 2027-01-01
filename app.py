#!/usr/bin/env python3
"""Chip Council app — Vanguard Coherent Systems.

Full phone-usable app: signup/login, type a chip idea, run the
Seal -> Design -> Attack -> Verdict flow, keep run history, view the
honest proof ledger.

Honesty boundary (shown in the UI too): this hosted app runs the
*preview engine* — it seals your spec, generates an architecture +
RTL sketch, and attacks it with named checks. It does NOT run full
physical sign-off (place-and-route / timing / DRC / LVS) in the
browser; the ledger page shows the real physical rows measured
offline. Verdicts here are therefore "READY FOR ENGINEER REVIEW" or
"NOT YET JUDGED" — never a silicon proof claim.

$0 stack: Python standard library only. Accounts/runs persist to a
JSON file when the filesystem allows (DATA_FILE env); on free
ephemeral hosting they reset when the instance restarts — the UI
says so. Passwords are PBKDF2-hashed, never stored or logged plain.
Public wording: Vanguard Intelligence only.
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
LEDGER = json.load(open(os.path.join(HERE, "ledger.json"), encoding="utf-8"))
import triage as triage_mod  # Layer 1 audit guard; core stays autonomous designer
DATA_FILE = os.environ.get("DATA_FILE", os.path.join(HERE, "data.json"))
SESSION_TTL = 7 * 24 * 3600
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
LOCK = threading.Lock()


# ---------------------------------------------------------------- store
class Store:
    def __init__(self, path):
        self.path = path
        self.users = {}     # email -> {salt, hash, name, created}
        self.sessions = {}  # token -> {email, expires}
        self.runs = {}      # id -> run dict (with owner email)
        self.load()

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
            self.users, self.runs = d.get("users", {}), d.get("runs", {})
        except Exception:
            pass  # fresh / ephemeral start is expected on free hosting

    def save(self):
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"users": self.users, "runs": self.runs}, f)
            os.replace(tmp, self.path)
        except Exception:
            pass  # read-only fs: keep serving from memory


STORE = Store(DATA_FILE)


def _hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(),
                               bytes.fromhex(salt), 120_000).hex()


def signup(email, password, name=""):
    email = (email or "").strip().lower()
    if not EMAIL_RE.match(email):
        raise ValueError("Enter a valid email address.")
    if not password or len(password) < 8:
        raise ValueError("Password must be at least 8 characters.")
    with LOCK:
        if email in STORE.users:
            raise ValueError("Account already exists — log in instead.")
        salt = secrets.token_hex(16)
        STORE.users[email] = {"salt": salt, "hash": _hash(password, salt),
                              "name": (name or "").strip()[:60],
                              "created": int(time.time())}
        STORE.save()
    return _session(email)


def login(email, password):
    email = (email or "").strip().lower()
    u = STORE.users.get(email)
    if not u or not hmac.compare_digest(u["hash"],
                                        _hash(password or "", u["salt"])):
        raise ValueError("Invalid email or password.")
    return _session(email)


def _session(email):
    token = secrets.token_urlsafe(32)
    STORE.sessions[token] = {"email": email,
                             "expires": time.time() + SESSION_TTL}
    return token


def user_for(token):
    s = STORE.sessions.get(token or "")
    if not s or time.time() >= s["expires"]:
        return None
    u = STORE.users.get(s["email"])
    return {"email": s["email"], "name": u["name"]} if u else None


# ------------------------------------------------------- preview engine
KINDS = [
    ("ai", ("ai ", "neural", "accelerator", "inference", "matrix", "ml "),
     ["MAC array", "weight SRAM", "activation unit", "DMA", "host interface"]),
    ("cpu", ("cpu", "processor", "risc", "core"),
     ["fetch", "decode", "ALU", "register file", "load/store", "interrupt unit"]),
    ("alu", ("alu", "calculator", "arithmetic"),
     ["adder", "multiplier", "logic unit", "shifter", "flags"]),
    ("uart", ("uart", "serial"),
     ["baud generator", "TX FIFO", "RX FIFO", "framing checker"]),
    ("spi", ("spi",), ["clock divider", "shift register", "CS controller"]),
    ("i2c", ("i2c",), ["SCL generator", "ACK handler", "address matcher"]),
    ("timer", ("timer", "pwm", "counter"),
     ["prescaler", "compare unit", "capture register"]),
    ("sensor", ("sensor", "adc", "temperature"),
     ["sample controller", "filter", "threshold comparator", "host interface"]),
    ("memory", ("memory", "cache", "sram"),
     ["tag array", "data array", "replacement policy", "miss handler"]),
    ("soc", ("soc", "system on chip", "chip"),
     ["CPU core", "bus fabric", "memory controller", "peripherals", "clock/reset"]),
]
INTERFACES = ("spi", "i2c", "uart", "axi", "wishbone", "gpio", "usb", "pcie")


def parse_idea(idea, clock_mhz=None, bits=None):
    text = " " + (idea or "").strip().lower() + " "
    kind, blocks = "soc", KINDS[-1][2]
    for k, keys, bl in KINDS:
        if any(key in text for key in keys):
            kind, blocks = k, bl
            break
    m = re.search(r"(\d+(?:\.\d+)?)\s*(ghz|mhz)", text)
    if clock_mhz is None and m:
        clock_mhz = float(m.group(1)) * (1000 if m.group(2) == "ghz" else 1)
    m = re.search(r"\b(8|16|32|64)[ -]?bit\b", text)
    if bits is None and m:
        bits = int(m.group(1))
    return {
        "idea": (idea or "").strip(),
        "kind": kind,
        "blocks": blocks,
        "clock_mhz": clock_mhz or 50,
        "bits": bits or 32,
        "interfaces": [i.upper() for i in INTERFACES if i in text],
        "has_reset": any(w in text for w in ("reset", "rst")),
        "has_power_budget": any(w in text for w in ("mw", "watt", "power budget")),
        "has_test_criteria": any(w in text for w in
                                 ("test", "verify", "must pass", "accuracy")),
    }


def rtl_sketch(spec, name):
    return f"""// {name} - RTL sketch generated by Chip Council preview engine
// Architecture sketch only: not synthesised, not signed off.
module {name} #(
    parameter WIDTH = {spec['bits']}
) (
    input  wire             clk,      // target {spec['clock_mhz']:g} MHz
    input  wire             rst_n,
    input  wire [WIDTH-1:0] data_in,
    input  wire             valid_in,
    output reg  [WIDTH-1:0] data_out,
    output reg              valid_out
);
    // Blocks: {', '.join(spec['blocks'])}
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            data_out  <= {{WIDTH{{1'b0}}}};
            valid_out <= 1'b0;
        end else begin
            data_out  <= data_in;   // datapath placeholder
            valid_out <= valid_in;
        end
    end
endmodule
"""


def design_run(email, idea, clock_mhz=None, bits=None):
    if not (idea or "").strip():
        raise ValueError("Describe the chip you want to create first.")
    if len(idea) > 2000:
        raise ValueError("Keep the idea under 2000 characters.")
    spec = parse_idea(idea, clock_mhz, bits)
    name = re.sub(r"[^a-z0-9]+", "_", spec["idea"].lower())[:32].strip("_") \
        or "my_chip"
    if name[0].isdigit():
        name = "chip_" + name
    canonical = json.dumps(spec, sort_keys=True)
    seal = hashlib.sha256(canonical.encode()).hexdigest()

    # Attack: named checks, holes stay visible. Timing check uses our
    # own measured evidence: rate_gate missed SS timing at 60-100 MHz
    # on Sky130, so high clocks are flagged, never waved through.
    checks = []

    def check(label, ok, detail):
        checks.append({"check": label, "pass": bool(ok), "detail": detail})

    check("Spec sealed (hash locked, no silent changes)", True,
          "sha256:" + seal[:16] + "…")
    check("Architecture blocks named", True, ", ".join(spec["blocks"]))
    check("Clock target realistic for preview evidence",
          spec["clock_mhz"] <= 50,
          f"{spec['clock_mhz']:g} MHz target. Our measured Sky130 runs "
          "missed slow-corner timing at 69/100 MHz file-proven "
          "(60 MHz reported, not file-proven; see ledger), "
          "so anything above 50 MHz needs a timing plan.")
    check("Reset behaviour specified", spec["has_reset"],
          "Mention reset behaviour, or the design assumes async active-low rst_n.")
    check("Host interface specified", bool(spec["interfaces"]),
          "Interfaces: " + (", ".join(spec["interfaces"]) or
                            "none named — say SPI/I2C/UART/AXI/GPIO."))
    check("Power budget specified", spec["has_power_budget"],
          "Add a power budget (e.g. 'under 100 mW') to judge feasibility.")
    check("Test criteria specified", spec["has_test_criteria"],
          "Say how success is tested; untestable specs cannot be judged.")
    holes = [c for c in checks if not c["pass"]]
    verdict = ("READY FOR ENGINEER REVIEW" if not holes
               else "NOT YET JUDGED")
    run = {
        "id": secrets.token_hex(6), "owner": email,
        "created": int(time.time()), "name": name, "spec": spec,
        "seal": seal, "checks": checks,
        "holes": [c["check"] for c in holes],
        "verdict": verdict,
        "rtl_sketch": rtl_sketch(spec, name),
        "engine": "Chip Council preview engine (Vanguard Intelligence). "
                  "Spec seal + architecture + RTL sketch + named checks. "
                  "Physical sign-off (timing/DRC/LVS) is not run in-app; "
                  "see the proof ledger for measured physical rows.",
    }
    with LOCK:
        STORE.runs[run["id"]] = run
        STORE.save()
    return run


def public_run(run):
    return {k: v for k, v in run.items() if k != "owner"}


# ------------------------------------------------------------------- UI
HTML = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Chip Council — Vanguard Coherent Systems</title>
<style>
*{box-sizing:border-box}body{margin:0;font-family:system-ui,-apple-system,sans-serif;
background:#05070d;color:#e8edf7}
.wrap{max-width:760px;margin:0 auto;padding:20px 16px 96px}
h1{font-size:28px;margin:8px 0 2px}.sub{color:#9fb2d8;margin:0 0 18px}
.card{background:#0b1120;border:1px solid #26324d;border-radius:16px;
padding:18px;margin:14px 0}
input,textarea,select{width:100%;padding:14px;border-radius:12px;margin:6px 0 12px;
border:1px solid #33456b;background:#070c18;color:#e8edf7;font-size:16px}
button{width:100%;padding:15px;border:0;border-radius:12px;font-size:17px;
font-weight:700;background:#2f7bff;color:#fff;cursor:pointer}
button.ghost{background:#16223d;color:#cfe0ff;margin-top:10px}
.chip{display:inline-block;padding:9px 13px;margin:4px 4px 4px 0;border-radius:999px;
background:#16223d;color:#cfe0ff;border:1px solid #33456b;cursor:pointer;font-size:14px}
.row{display:flex;gap:10px}.row>div{flex:1}
.stage{display:flex;align-items:center;gap:12px;padding:12px 0;opacity:.35}
.stage.on{opacity:1}.dot{width:34px;height:34px;border-radius:50%;flex:none;
display:flex;align-items:center;justify-content:center;background:#16223d;font-weight:800}
.stage.done .dot{background:#1d7a3d}.stage.bad .dot{background:#8a2b2b}
.pass{color:#7dff9a}.fail{color:#ff9a9a}.muted{color:#9fb2d8;font-size:14px}
pre{white-space:pre-wrap;background:#070c18;border:1px solid #26324d;
border-radius:12px;padding:14px;overflow:auto;font-size:13px}
table{width:100%;border-collapse:collapse;font-size:14px}
td,th{border:1px solid #26324d;padding:8px;text-align:left}
nav{position:fixed;left:0;right:0;bottom:0;background:#0b1120ee;
border-top:1px solid #26324d;display:flex}
nav button{flex:1;background:none;color:#9fb2d8;border-radius:0;padding:16px 4px;font-size:15px}
nav button.on{color:#fff}
.err{color:#ff9a9a;min-height:20px}.verdict{font-size:20px;font-weight:800}
a{color:#5ea8ff}.hidden{display:none}
</style></head><body><div class="wrap">
<h1>Chip Council</h1>
<p class="sub">Vanguard Intelligence · Vanguard Coherent Systems<br>
Chip Council core: autonomous chip designer run by a council.
Type a chip idea. Watch it get sealed, designed, attacked, judged.</p>
<div class="card"><b>Layer 1 — Paid wedge (added):</b>
<span class="muted">spec-to-verification triage, mutation blind-spot
discovery, ledger-backed verdicts, human sign-off.</span><br>
<b>Layer 2 — Giant layer (experimental):</b>
<span class="muted">autonomous physical infrastructure, council
attack/repair loops, reproducible benchmarks. Not a sign-off claim.</span></div>

<section id="auth" class="card hidden">
<h2 id="authTitle">Create your account</h2>
<input id="name" placeholder="Your name (optional)" autocomplete="name">
<input id="email" type="email" placeholder="Email" autocomplete="email">
<input id="password" type="password" placeholder="Password (8+ characters)"
 autocomplete="current-password">
<p class="err" id="authErr"></p>
<button id="authBtn">Sign up &amp; enter</button>
<button class="ghost" id="authSwap">Already have an account? Log in</button>
<p class="muted">Free preview. On free hosting accounts/runs may reset
when the server restarts — download your run brief to keep it.</p>
</section>

<section id="view-create" class="hidden">
<div class="card">
<p class="muted" id="hello"></p>
<h2>Create a chip</h2>
<textarea id="idea" rows="4" placeholder="I want to create a 32-bit AI accelerator chip, 50 MHz, SPI interface, reset button, under 100 mW, test: matrix multiply must pass"></textarea>
<div>
<span class="chip" data-idea="32-bit AI accelerator chip, 50 MHz, SPI interface, async reset, under 100 mW, test: matrix multiply accuracy must pass">AI accelerator</span>
<span class="chip" data-idea="16-bit RISC CPU core, 50 MHz, UART interface, reset, under 50 mW, test: instruction suite must pass">RISC CPU</span>
<span class="chip" data-idea="Temperature sensor chip, 10 MHz, I2C interface, reset, under 5 mW, test: readings within 1 degree">Sensor chip</span>
</div>
<div class="row">
<div><label class="muted">Clock (MHz)</label>
<input id="clock" type="number" min="1" max="5000" placeholder="50"></div>
<div><label class="muted">Width (bits)</label>
<select id="bits"><option value="">Auto</option><option>8</option>
<option>16</option><option selected>32</option><option>64</option></select></div>
</div>
<p class="err" id="runErr"></p>
<button id="createBtn">Create my chip</button>
<p class="muted">Preview engine: seals your spec, designs the architecture
+ RTL sketch, attacks it with named checks. Full physical sign-off
(timing/DRC/LVS) is not run in-app — see Proof for measured rows.</p>
</div>
<div class="card hidden" id="flow">
<div class="stage" id="st-seal"><div class="dot">1</div><div><b>Seal</b>
<div class="muted" id="sealTxt">Locking your spec so it cannot silently change…</div></div></div>
<div class="stage" id="st-design"><div class="dot">2</div><div><b>Design</b>
<div class="muted" id="designTxt">Building the architecture…</div></div></div>
<div class="stage" id="st-attack"><div class="dot">3</div><div><b>Attack</b>
<div class="muted">Trying to break it before anyone builds it…</div></div></div>
<div class="stage" id="st-verdict"><div class="dot">4</div><div><b>Verdict</b>
<div class="muted" id="verdictTxt"></div></div></div>
<div id="result"></div>
</div>
</section>

<section id="view-runs" class="hidden"><div class="card">
<h2>My chips</h2><div id="runList" class="muted">No runs yet.</div></div></section>

<section id="view-proof" class="hidden"><div class="card">
<h2>Triage Console — Layer 1 audit</h2>
<p class="muted">Ledger-driven, internal non-ratified. This audits the
autonomous designer core; it does not replace it.
<a href="/triage.json">Download triage JSON</a> ·
<a href="/walkthrough.json">Download walkthrough JSON</a> ·
<a href="/ledger.json">Ledger JSON</a> ·
<a href="https://vanguardcoherent.netlify.app/results">Full results</a></p>
<div id="triageBox" class="muted">Loading ledger…</div>
<h3>Pricing</h3>
<p>Builder $99/mo · Evaluation $500–$5K · Pilot $15,000 (credited to
licence) · Team $999/mo after pilot proof. No checkout in this preview.</p>
<p class="muted">Delaware C-Corp is a roadmap target only — no
incorporation, title, customer, or logo claim.</p>
</div></section>

<nav id="tabs" class="hidden">
<button data-view="create" class="on">Create</button>
<button data-view="runs">My chips</button>
<button data-view="proof">Triage</button>
<button id="logoutBtn">Log out</button>
</nav>
</div>
<script>
const $=id=>document.getElementById(id);
const esc=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
let mode="signup";
async function api(path,opts={}){
  const r=await fetch(path,{headers:{"Content-Type":"application/json"},...opts});
  const d=await r.json().catch(()=>({}));
  if(!r.ok) throw new Error(d.error||"Something went wrong.");
  return d;
}
function show(view){
  for(const v of["create","runs","proof"])
    $("view-"+v).classList.toggle("hidden",v!==view);
  document.querySelectorAll("#tabs [data-view]").forEach(b=>
    b.classList.toggle("on",b.dataset.view===view));
  if(view==="runs") loadRuns();
  if(view==="proof") loadTriage();
}
document.querySelectorAll("#tabs [data-view]").forEach(b=>
  b.onclick=()=>show(b.dataset.view));
document.querySelectorAll(".chip").forEach(c=>
  c.onclick=()=>{$("idea").value=c.dataset.idea;});
$("authSwap").onclick=()=>{
  mode=mode==="signup"?"login":"signup";
  $("authTitle").textContent=mode==="signup"?"Create your account":"Welcome back";
  $("authBtn").textContent=mode==="signup"?"Sign up & enter":"Log in";
  $("authSwap").textContent=mode==="signup"?
    "Already have an account? Log in":"New here? Create an account";
  $("name").classList.toggle("hidden",mode==="login");
};
$("authBtn").onclick=async()=>{
  $("authErr").textContent="";
  try{
    const me=await api("/api/"+mode,{method:"POST",body:JSON.stringify({
      email:$("email").value,password:$("password").value,name:$("name").value})});
    enter(me);
  }catch(e){$("authErr").textContent=e.message;}
};
function enter(me){
  $("auth").classList.add("hidden");$("tabs").classList.remove("hidden");
  $("hello").textContent="Signed in as "+(me.name||me.email);
  show("create");
}
$("logoutBtn").onclick=async()=>{
  await api("/api/logout",{method:"POST",body:"{}"}).catch(()=>{});
  location.reload();
};
const wait=ms=>new Promise(r=>setTimeout(r,ms));
$("createBtn").onclick=async()=>{
  $("runErr").textContent="";$("result").innerHTML="";
  $("flow").classList.remove("hidden");
  for(const s of["seal","design","attack","verdict"]){
    $("st-"+s).className="stage";}
  $("createBtn").disabled=true;
  try{
    $("st-seal").classList.add("on");
    const run=await api("/api/design",{method:"POST",body:JSON.stringify({
      idea:$("idea").value,
      clock_mhz:$("clock").value?Number($("clock").value):null,
      bits:$("bits").value?Number($("bits").value):null})});
    await wait(600);
    $("sealTxt").textContent="Sealed · sha256:"+run.seal.slice(0,16)+"…";
    $("st-seal").classList.add("done");$("st-design").classList.add("on");
    await wait(700);
    $("designTxt").textContent=run.spec.kind.toUpperCase()+" · "+
      run.spec.bits+"-bit · "+run.spec.clock_mhz+" MHz · "+
      run.spec.blocks.join(", ");
    $("st-design").classList.add("done");$("st-attack").classList.add("on");
    await wait(800);
    $("st-attack").classList.add(run.holes.length?"bad":"done");
    $("st-verdict").classList.add("on");
    $("verdictTxt").textContent=run.verdict;
    $("st-verdict").classList.add(run.holes.length?"bad":"done");
    $("result").innerHTML=
      '<p class="verdict '+(run.holes.length?"fail":"pass")+'">'+esc(run.verdict)+"</p>"+
      (run.holes.length?'<p class="muted">Holes to fix: '+esc(run.holes.join(" · "))+"</p>":"")+
      "<h3>Attack checks</h3>"+run.checks.map(c=>
        '<p>'+(c.pass?'<span class="pass">✓</span>':'<span class="fail">✗</span>')+
        " <b>"+esc(c.check)+"</b><br><span class='muted'>"+esc(c.detail)+"</span></p>").join("")+
      "<h3>RTL sketch</h3><pre>"+esc(run.rtl_sketch)+"</pre>"+
      '<p class="muted">'+esc(run.engine)+"</p>"+
      '<a href="/api/runs/'+run.id+'/download">Download run brief (JSON)</a>';
  }catch(e){$("runErr").textContent=e.message;}
  $("createBtn").disabled=false;
};
async function loadTriage(){
  try{
    const d=await api("/api/triage");
    const rows=d.rate_gate.map(r=>"<tr><td>"+r.mhz+"</td><td>"+r.wns_ns+
      "ns</td><td>"+r.magic_drc+"/"+r.klayout_drc+"</td><td>"+
      r.route_drc_iter0+"</td><td>"+(r.route_drc_final===null?
      "UNVERIFIED":r.route_drc_final+" (iter"+r.route_drc_final_iteration+")")+
      "</td><td>"+r.lvs+"</td><td>"+(r.gds?"yes":"no")+"</td><td class='fail'>"+
      esc(r.status)+"</td><td>"+esc(r.evidence_status)+
      "<br>file_proven: "+r.file_proven+"<br>source_sha: "+
      (r.source_sha?esc(r.source_sha.slice(0,12))+"…":"null ("+
      esc(r.source_sha_status)+")")+"<br>route_stage iter0="+
      r.route_stage.iter0+" final="+(r.route_stage.final===null?
      r.route_stage.final_status:r.route_stage.final+
      " (iter"+r.route_stage.final_iteration+")")+"</td></tr>").join("");
    const w=d.walkthrough;
    $("triageBox").innerHTML=
      "<p><b>"+esc(d.classification)+"</b><br>Arch Directed 687/687 · 177 cases · "+
      "Compliance2 975/975 · 282 cases · Mutation "+esc(d.mutation.score)+
      " · blind spots "+esc(d.mutation.blind_spots.join(", "))+
      "<br>Pending rows: "+d.pending_rows+" · rv32: "+esc(d.rv32.status)+
      "<br>Commits: app "+esc(d.metadata.app_commit)+" · README "+
      esc(d.metadata.readme_commit)+" (source labels)</p>"+
      "<h3>Physical runs (Sky130, SS corner, core 16,407 µm²)</h3>"+
      "<table><tr><th>MHz</th><th>WNS</th><th>Magic/KLayout DRC</th>"+
      "<th>Route iter0</th><th>Route final</th><th>LVS</th><th>GDS</th>"+
      "<th>Status</th><th>Evidence</th></tr>"+rows+"</table>"+
      "<p class='fail'>Guard: flat DRC 0 blocked · fmax blocked · "+
      "timing-pass blocked. "+esc(d.guard.allowed_wording)+"</p>"+
      "<h3>Sample walkthrough — Layer 1 triage</h3>"+
      "<p class='fail'>Layer 1 triage only · human sign-off required · "+
      "not a Layer 2 autonomous physical claim.</p>"+
      "<p>Failing constraint: rate_gate "+
      w.step_1_failing_constraint.mhz+" MHz, WNS "+
      w.step_1_failing_constraint.wns_ns+" ns ("+
      esc(w.step_1_failing_constraint.evidence_status)+") → blind spots "+
      esc(w.step_2_mutation_blind_spots.blind_spots_open.join(", "))+"</p>"+
      w.step_3_ranked_root_cause_hypotheses.map(h=>"<p>"+h.rank+". <b>"+
        esc(h.hypothesis)+"</b><br><span class='muted'>"+esc(h.evidence)+
        "</span></p>").join("")+
      "<p><b>"+esc(w.step_4_proposed_repair_diff.status)+"</b> — "+
      esc(w.step_4_proposed_repair_diff.verdict_after_proposal)+"</p><pre>"+
      esc(w.step_4_proposed_repair_diff.diff)+"</pre>"+
      "<p class='muted'>Ledger before sha256 "+
      w.step_5_diffed_ledger_proof.before_sha256.slice(0,16)+
      "… → after "+w.step_5_diffed_ledger_proof.after_sha256.slice(0,16)+
      "… · changed: "+esc(w.step_5_diffed_ledger_proof.changed_keys.join(", "))+
      " only. No measured number changed, no PASS created.</p>";
  }catch(e){$("triageBox").textContent=e.message;}
}
async function loadRuns(){
  try{
    const d=await api("/api/runs");
    $("runList").innerHTML=d.runs.length?d.runs.map(r=>
      "<p><b>"+esc(r.name)+"</b> · "+esc(r.spec.kind)+" · "+
      '<span class="'+(r.holes.length?"fail":"pass")+'">'+esc(r.verdict)+"</span><br>"+
      '<span class="muted">'+esc(r.spec.idea)+"</span></p>").join("")
      :"No runs yet — create your first chip.";
  }catch(e){$("runList").textContent=e.message;}
}
api("/api/me").then(enter).catch(()=>$("auth").classList.remove("hidden"));
</script></body></html>
"""


# ---------------------------------------------------------------- server
class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json", cookie=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body)

    def _token(self):
        for part in (self.headers.get("Cookie") or "").split(";"):
            if part.strip().startswith("cc_session="):
                return part.strip()[len("cc_session="):]
        return None

    def _body(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
            return json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            return {}

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/":
            return self._send(200, HTML, "text/html")
        if path == "/health":
            return self._send(200, {"status": "ok",
                                    "service": "chip-council-demo"})
        if path == "/ledger.json":
            return self._send(200, triage_mod.ledger_export(LEDGER))
        if path in ("/api/triage", "/triage.json"):
            return self._send(200, triage_mod.triage_payload(LEDGER))
        if path == "/walkthrough.json":
            return self._send(200, triage_mod.build_walkthrough(LEDGER))
        if path == "/api/me":
            me = user_for(self._token())
            return self._send(200, me) if me else \
                self._send(401, {"error": "Not signed in."})
        if path == "/api/runs":
            me = user_for(self._token())
            if not me:
                return self._send(401, {"error": "Not signed in."})
            runs = [public_run(r) for r in STORE.runs.values()
                    if r["owner"] == me["email"]]
            runs.sort(key=lambda r: -r["created"])
            return self._send(200, {"runs": runs})
        m = re.match(r"^/api/runs/([a-f0-9]+)/download$", path)
        if m:
            me = user_for(self._token())
            run = STORE.runs.get(m.group(1))
            if not me or not run or run["owner"] != me["email"]:
                return self._send(404, {"error": "Run not found."})
            return self._send(200, public_run(run))
        return self._send(404, {"error": "Not found."})

    def do_POST(self):
        path = urlparse(self.path).path
        body = self._body()
        try:
            if path in ("/api/signup", "/api/login"):
                fn = signup if path.endswith("signup") else login
                token = fn(body.get("email"), body.get("password"),
                           body.get("name", "")) if fn is signup else \
                    fn(body.get("email"), body.get("password"))
                cookie = (f"cc_session={token}; HttpOnly; Path=/; "
                          f"Max-Age={SESSION_TTL}; SameSite=Lax")
                return self._send(200, user_for(token), cookie=cookie)
            if path == "/api/logout":
                STORE.sessions.pop(self._token() or "", None)
                return self._send(200, {"ok": True},
                                  cookie="cc_session=; HttpOnly; Path=/; "
                                         "Max-Age=0; SameSite=Lax")
            if path == "/api/design":
                me = user_for(self._token())
                if not me:
                    return self._send(401, {"error": "Sign up or log in first."})
                run = design_run(me["email"], body.get("idea"),
                                 body.get("clock_mhz"), body.get("bits"))
                return self._send(200, public_run(run))
        except ValueError as e:
            return self._send(400, {"error": str(e)})
        return self._send(404, {"error": "Not found."})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
