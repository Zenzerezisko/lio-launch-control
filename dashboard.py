from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from policy import REPORTS, build_dashboard, decide, simulate  # noqa: E402

HOST, PORT = "127.0.0.1", 8000

PAGE = r'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Launch Control Room</title><style>
:root{color-scheme:dark;--bg:#0d1214;--panel:#151e20;--panel2:#1a2526;--line:#293638;--text:#e9f1ee;--muted:#91a19e;--lime:#c0f66b;--red:#ff8376;--amber:#f4c66b;--blue:#8dc5ff}*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 70% -30%,#253b34 0,transparent 55%),var(--bg);color:var(--text);font:14px/1.5 Inter,Segoe UI,Arial,sans-serif}main{max-width:1380px;margin:auto;padding:28px 28px 70px}.top{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid var(--line);padding-bottom:22px}.eyebrow{font-size:11px;letter-spacing:.18em;text-transform:uppercase;color:var(--lime);font-weight:800}h1{font-size:30px;letter-spacing:-.04em;margin:4px 0}.muted{color:var(--muted)}button{border:0;border-radius:8px;background:var(--lime);color:#142016;padding:9px 13px;font-weight:750;cursor:pointer}button.secondary{color:var(--text);background:transparent;border:1px solid var(--line)}button.danger{color:#ffd7d2;background:#492a29}button:disabled{opacity:.5;cursor:wait}.layout{display:grid;grid-template-columns:repeat(12,1fr);gap:14px;margin-top:18px}.panel,.metric{background:linear-gradient(145deg,var(--panel),#12191a);border:1px solid var(--line);border-radius:13px;padding:17px}.metric{grid-column:span 3}.metric strong{display:block;font-size:27px;line-height:1.2}.metric span{color:var(--muted);font-size:12px}.wide{grid-column:span 8}.side{grid-column:span 4}.full{grid-column:span 12}h2{font-size:16px;margin:0 0 12px}.subhead{color:var(--muted);font-size:12px;margin-top:-8px;margin-bottom:12px}.row{border-top:1px solid var(--line);padding:13px 0}.row:first-of-type{border-top:0}.rowhead{display:flex;justify-content:space-between;gap:12px;align-items:start}.tag{border-radius:99px;background:#283a2a;color:var(--lime);padding:3px 9px;font-size:11px;font-weight:800;white-space:nowrap}.tag.red{background:#482a28;color:#ffaaa1}.tag.amber{background:#40361f;color:var(--amber)}.tag.blue{background:#203447;color:var(--blue)}.facts{display:flex;gap:15px;flex-wrap:wrap;color:var(--muted);font-size:12px;margin:5px 0}.callout{border-left:2px solid var(--lime);background:var(--panel2);padding:10px 12px;margin-top:8px;color:#d9e5e0;font-size:13px}.btnrow{display:flex;gap:8px;margin-top:10px;align-items:center}.progress{height:7px;background:#293638;border-radius:8px;margin:8px 0;overflow:hidden}.progress i{height:100%;display:block;background:var(--lime)}.kv{display:flex;justify-content:space-between;gap:14px;padding:8px 0;border-bottom:1px solid var(--line)}.kv:last-child{border:0}.pill{display:inline-block;background:#222e2e;border:1px solid var(--line);border-radius:20px;padding:3px 8px;color:var(--muted);font-size:11px}.table{width:100%;border-collapse:collapse;font-size:12px}.table td,.table th{text-align:left;padding:8px;border-bottom:1px solid var(--line)}.table th{color:var(--muted);font-weight:600}.history{font:11px/1.5 ui-monospace,Consolas,monospace;color:#acbbb6;max-height:300px;overflow:auto}.history div{padding:7px 0;border-bottom:1px solid var(--line)}.empty{color:var(--muted);padding:12px 0}.source{font-size:11px;color:var(--muted);margin-top:15px}.banner{padding:10px 13px;background:#18211e;border:1px solid var(--line);border-radius:9px;margin-top:12px;color:var(--muted);font-size:12px}@media(max-width:850px){.metric{grid-column:span 6}.wide,.side{grid-column:span 12}}@media(max-width:520px){main{padding:18px 12px}.metric{grid-column:span 12}.top{align-items:flex-start;gap:12px;flex-direction:column}}
</style></head><body><main><div class="top"><div><div class="eyebrow">Lio / Keep the Line Running</div><h1>Launch Control Room</h1><div id="meta" class="muted">Loading local operations snapshot…</div></div><button id="refresh">↻ Refresh analysis</button></div><div id="app"></div></main><script>
const app=document.querySelector('#app');function e(tag,cls='',txt=''){let n=document.createElement(tag);n.className=cls;n.textContent=txt;return n}function section(title,cls='panel'){let n=e('section',cls);n.append(e('h2','',title));return n}function money(v,c){return v==null?'price not provided':`${v} ${c}`}function fmt(v){return Number(v||0).toLocaleString()}
function render(d){document.querySelector('#meta').textContent=`Snapshot as of ${d.as_of} · Launch target ${d.launch_date||'unknown'} · ${d.data_source}`;app.replaceChildren();let g=e('div','layout');for(let [n,v] of [['Launch readiness',`${d.readiness_percent}%`],['Production packed',`${fmt(d.production.reduce((a,p)=>a+p.packed,0))} units`],['Component shortages',d.shortages.length],['Pending manager approvals',d.pending_approvals]]){let x=e('div','metric');x.append(e('strong','',String(v)),e('span','',n));g.append(x)}g.append(e('div','full muted',`${d.readiness_method} Packout ${d.production_progress_percent}% · remaining material coverage ${d.material_coverage_percent}%.`));
let prod=section('Production progress','panel wide');prod.append(e('div','subhead','Packed output against each day one launch target'));for(let p of d.production){let x=e('div','row');x.append(e('strong','',p.id));let bar=e('div','progress');let fill=e('i');fill.style.width=`${Math.min(p.progress_percent,100)}%`;bar.append(fill);x.append(bar,e('div','facts',`${fmt(p.packed)} packed / ${fmt(p.target)} target · ${fmt(p.remaining)} remaining · ${p.progress_percent}%`));prod.append(x)}g.append(prod);
let supplier=section('Supplier risk','panel side');supplier.append(e('div','subhead','Recorded delivery history and current supplier notices'));for(let a of d.supplier_alerts){let x=e('div','row'),h=e('div','rowhead');h.append(e('strong','',a.supplier_name),e('span','tag amber','Attention'));x.append(h,e('div','callout',`${a.component_id}${a.assembly_id!==a.component_id?` embedded in ${a.assembly_id}`:''} · ${a.note}`));supplier.append(x)}if(!d.suppliers.length)supplier.append(e('div','empty','Supplier data unavailable.'));for(let s of d.suppliers){let x=e('div','kv');x.append(e('span','',s.name));x.append(e('span','pill',`${s.qualification} · ${s.on_time_rate==null?'no history':`${s.on_time_rate}% on time`}`));supplier.append(x)}g.append(supplier);
let shortages=section('Critical shortages','panel wide');shortages.append(e('div','subhead','Demand is calculated from remaining launch quantities and the active BOM; availability is the supplied stock snapshot.'));if(!d.shortages.length)shortages.append(e('div','empty','No shortage against the current snapshot.'));for(let s of d.shortages){let x=e('div','row'),h=e('div','rowhead');h.append(e('strong','',`${s.id} · ${fmt(s.shortage)} units short`),e('span',`tag ${s.critical?'red':'amber'}`,s.critical?'Critical component':'Shortage'));x.append(h,e('div','facts',`${s.description} · needed ${fmt(s.required)} · stock ${fmt(s.available)} · affects ${s.products.join(', ')||'launch'}`));let candidates=s.alternatives.map(a=>`${a.name}: ${a.qualification}, listed share ${a.share*100}%, listed LT ${a.lead_time_days??'unknown'} days, MOQ ${a.moq??'unknown'}, ${money(a.unit_price,a.currency)}. Capacity and current availability unconfirmed.`).join(' ');x.append(e('div','callout',candidates||'No qualified alternate supplier was identified from component listings. Supplier listings alone do not confirm capacity, price quote, or delivery date.'));shortages.append(x)}g.append(shortages);
let risks=section('Delayed and at-risk shipments','panel side');risks.append(e('div','subhead','Open shipment status and ETA are reported facts; ETA is not a delivery confirmation.'));if(!d.risks.length)risks.append(e('div','empty','No shipment issue in the snapshot.'));for(let r of d.risks){let x=e('div','row'),h=e('div','rowhead');h.append(e('strong','',r.id),e('span',`tag ${r.priority==='Critical'?'red':'amber'}`,r.priority));x.append(h,e('div','facts',`${r.supplier_id} · ${r.status} · ETA ${r.eta||'unknown'} · ${r.route_id}`));x.append(e('div','callout',`${r.origin} → ${r.destination}${r.note?' · '+r.note:''} · Components: ${r.materials.map(m=>`${m.id}${m.shortage?' (short '+fmt(m.shortage)+')':''}`).join(', ')||'none mapped'}`));risks.append(x)}g.append(risks);
let actions=section('Recommended actions & approval queue','panel full');actions.append(e('div','subhead','The policy engine assigns authority. Approving a proposal records manager approval; any follow-up is clearly marked as a local demo simulation.'));if(!d.actions.length)actions.append(e('div','empty','No actions currently proposed.'));for(let a of d.actions){let st=a.state||{},x=e('div','row'),h=e('div','rowhead');h.append(e('strong','',a.title),e('span','tag blue',a.autonomy));x.append(h,e('div','callout',a.description));let row=e('div','btnrow');row.append(e('span','pill',st.execution==='demo_simulated_only'?'Demo simulated only':st.decision==='approved'?`Approved by ${st.manager||'manager'}`:st.decision==='rejected'?'Rejected':'Approval pending'));if((st.decision||'pending')==='pending'){let name=document.createElement('input');name.placeholder='Manager name';name.setAttribute('aria-label','Manager name');name.style='background:#101718;border:1px solid #394747;color:#fff;padding:8px;border-radius:7px;width:150px';let yes=e('button','','Approve');let no=e('button','danger','Reject');yes.onclick=()=>decision(a.id,'approved',name.value);no.onclick=()=>decision(a.id,'rejected',name.value);row.append(name,yes,no)}else if(st.decision==='approved'&&st.execution!=='demo_simulated_only'){let name=document.createElement('input');name.placeholder='Manager name';name.setAttribute('aria-label','Manager name');name.style='background:#101718;border:1px solid #394747;color:#fff;padding:8px;border-radius:7px;width:150px';let sim=e('button','secondary','Simulate demo action');sim.onclick=()=>simulate(a.id,name.value);row.append(name,sim)}x.append(row);actions.append(x)}g.append(actions);
let eng=section('Engineering changes & control notes','panel side');if(!d.engineering_changes.length)eng.append(e('div','empty','No engineering changes found.'));for(let c of d.engineering_changes)eng.append(e('div','row',`${c.component}: ${c.field} ${c.old||''} → ${c.new||''}. ${c.severity} (${c.changed_by||'source record'}).`));g.append(eng);
let levels=section('Autonomy policy','panel side');for(let l of d.autonomy_policy){let x=e('div','row');x.append(e('strong','',`Level ${l.level} · ${l.name}`),e('div','muted',l.scope));levels.append(x)}g.append(levels);
let hist=section('Decision & audit history','panel full');hist.append(e('div','subhead',`Append-only event log: ${d.audit_file}`));if(!d.history.length)hist.append(e('div','empty','No approvals or actions recorded.'));let box=e('div','history');for(let z of d.history)box.append(e('div','',`${z.timestamp} · ${z.type} · ${z.entity_id} · ${JSON.stringify(z.details)}`));hist.append(box);g.append(hist);let foot=e('div','banner',`${d.ai_status} ${d.limitations.join(' ')}`);g.append(foot);app.append(g)}
async function post(path,payload){const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)}),v=await r.json();if(!r.ok)throw Error(v.error||'Request failed');await load()}async function decision(id,decision,manager){if(!manager.trim())return alert('Enter the manager name to record this decision.');try{await post('/api/decision',{action_id:id,decision,manager})}catch(x){alert(x.message)}}async function simulate(id,manager){if(!manager.trim())return alert('Enter the manager name.');if(!confirm('This records a local demo simulation only. No supplier, carrier, order, or shipment will be contacted or changed. Continue?'))return;try{await post('/api/simulate',{action_id:id,manager})}catch(x){alert(x.message)}}async function load(){document.querySelector('#refresh').disabled=true;try{let r=await fetch('/api/dashboard',{cache:'no-store'});let d=await r.json();if(!r.ok)throw Error(d.error||'Could not load analysis');render(d)}catch(x){app.textContent=x.message}finally{document.querySelector('#refresh').disabled=false}}document.querySelector('#refresh').onclick=load;load();
</script></body></html>'''

# The operations page uses a warm, low-contrast editorial treatment: quiet
# surfaces, restrained terracotta accents, and generous spacing.
PAGE = PAGE.replace(
    '<div id="app"></div>',
    '<div class="intro"><div><span class="intro-kicker">OPERATIONS BRIEF</span>'
    '<div class="intro-title">A clearer view of launch readiness.</div>'
    '<p>Review the supplied snapshot, understand what is at risk, and route decisions to a manager.</p>'
    '</div><div class="intro-mark">LC<span>LAUNCH<br>MONITOR</span></div></div><div id="app"></div>',
)
PAGE = PAGE.replace("</style>", "</style>" + r'''<style>
:root{color-scheme:light;--bg:#f7f6f2;--panel:#fffefa;--panel2:#f6f3ed;--line:#e9e6de;--text:#2c2b27;--muted:#85837c;--lime:#bd694d;--red:#a84e40;--amber:#9a6b27;--blue:#526a80}*{box-sizing:border-box}body{background:var(--bg);color:var(--text);font-family:Inter,"Segoe UI",Arial,sans-serif;line-height:1.55}main{max-width:1320px;padding:34px clamp(18px,4vw,58px) 72px}.top{border-color:var(--line);padding-bottom:18px}.eyebrow{color:var(--lime);font-size:10px;letter-spacing:.15em}h1{font:500 35px/1.15 Georgia,"Times New Roman",serif;letter-spacing:-.04em;color:#292823}.muted{color:var(--muted)}button{background:#b96045;color:#fff;border-radius:7px;padding:9px 13px;font-size:12px;transition:background .15s,transform .15s}button:hover{background:#994d37;transform:translateY(-1px)}button.secondary{color:#5d5a53;background:transparent;border:1px solid #dedad1}button.secondary:hover{background:#f2efe9}button.danger{color:#a24f44;background:#fff9f7;border:1px solid #edd8d2}button.danger:hover{background:#f8eeeb}.intro{display:flex;justify-content:space-between;align-items:center;margin:25px 0 17px;padding:17px 20px;background:#f0ede5;border:1px solid #e8e3d9;border-radius:12px}.intro-kicker{font-size:9px;font-weight:750;letter-spacing:.16em;color:#a95c43}.intro-title{font:20px/1.3 Georgia,"Times New Roman",serif;margin:3px 0;color:#33312c}.intro p{font-size:11px;color:#77746c;margin:2px 0 0}.intro-mark{display:flex;align-items:center;gap:9px;color:#a85c44;font:30px Georgia,serif;padding-left:18px}.intro-mark span{font:700 8px/1.5 Inter,"Segoe UI",sans-serif;letter-spacing:.13em;color:#88847a}.layout{gap:13px;margin-top:12px}.panel,.metric{background:var(--panel);border:1px solid var(--line);border-radius:11px;box-shadow:0 6px 22px rgba(55,47,34,.035);padding:17px 18px}.metric{padding:16px 18px;position:relative;overflow:hidden}.metric:before{content:"";position:absolute;inset:0 auto 0 0;width:3px;background:#c47a5f}.metric strong{font:28px/1.15 Georgia,"Times New Roman",serif;color:#302f2a}.metric span{font-size:10px;color:#858279;margin-top:5px}.panel h2{font-size:13px;font-weight:700;color:#35342f;letter-spacing:.005em}.subhead{font-size:10px;color:#8a877e}.row{border-color:#eeece6;padding:12px 0}.row strong{font-size:11px}.rowhead{align-items:center}.facts{font-size:10px;color:#858279}.tag{background:#edf1eb;color:#54735b;font-size:9px;padding:3px 8px}.tag.red{background:#f8ece9;color:#a84e40}.tag.amber{background:#f7f0e2;color:#946723}.tag.blue{background:#edf1f4;color:#526a80}.callout{background:#f7f4ed;border-left:2px solid #d5a18e;border-radius:0 5px 5px 0;color:#65635c;padding:9px 11px;font-size:10px}.btnrow{gap:7px}.btnrow input{background:#fffefa!important;color:#383731!important;border:1px solid #e2ded5!important;border-radius:6px;padding:8px 9px!important;font-size:10px}.btnrow input:focus{outline:2px solid #ecd8cf}.progress{background:#efede7;height:6px}.progress i{background:#839578}.kv{border-color:#efede7}.kv span:first-child{font-size:10px;color:#55534d}.pill{background:#f4f1ea;border-color:#ebe7de;color:#716e66}.history{font-size:9px;color:#77756d}.history div{border-color:#efede7;padding:7px 0}.empty{color:#918e85;font-size:11px}.banner{background:#f2f0e9;border-color:#e8e4da;color:#77746c;font-size:9px}.full.muted{font-size:9px;color:#89867e}@media(max-width:700px){main{padding:20px 14px 42px}.intro{padding:14px}.intro-title{font-size:17px}.intro-mark{font-size:23px;padding-left:8px}.top{align-items:flex-start;gap:12px;flex-direction:column}.metric{grid-column:span 6}.wide,.side{grid-column:span 12}}@media(max-width:430px){.intro-mark{display:none}.metric{padding:13px}.metric strong{font-size:23px}.layout{gap:9px}}
</style>''')


class Handler(BaseHTTPRequestHandler):
    def send_json(self, code, value):
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def payload(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length > 4096:
            raise ValueError("Request too large")
        value = json.loads(self.rfile.read(length) or b"{}")
        if not isinstance(value, dict):
            raise ValueError("JSON object required")
        return value

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/dashboard":
            try:
                self.send_json(200, build_dashboard())
            except Exception as exc:
                self.send_json(500, {"error": str(exc)})
        elif path == "/":
            body = PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_json(404, {"error": "Not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            payload = self.payload()
            if path == "/api/decision":
                result = decide(str(payload.get("action_id", "")), str(payload.get("decision", "")), str(payload.get("manager", "")))
            elif path == "/api/simulate":
                result = simulate(str(payload.get("action_id", "")), str(payload.get("manager", "")))
            else:
                return self.send_json(404, {"error": "Not found"})
            self.send_json(200, {"ok": True, "state": result})
        except PermissionError as exc:
            self.send_json(403, {"error": str(exc)})
        except (ValueError, json.JSONDecodeError) as exc:
            self.send_json(400, {"error": str(exc)})
        except OSError as exc:
            self.send_json(500, {"error": f"Could not save action state: {exc}"})

    def log_message(self, fmt, *args):
        print("[%s] %s" % (self.log_date_time_string(), fmt % args))


def run(host=HOST, port=PORT):
    from risk_engine import DATA
    if not (DATA / "erp" / "open_shipments.csv").is_file():
        raise SystemExit(f"Soony snapshot missing: {DATA}")
    print(f"Launch Control Room: http://{host}:{port}")
    print("Ctrl+C stops the local dashboard.")
    ThreadingHTTPServer((host, port), Handler).serve_forever()


if __name__ == "__main__":
    run()
