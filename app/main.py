import csv, io
from urllib.parse import urlparse
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse, StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import desc
from .db import init_db, get_db
from .models import Lead
from .schemas import LeadRunRequest
from .config import get_settings
from .search import search_web, SearchConfigurationError
from .verify import extract_email, check_website, check_email, verification_status
from .contact import discover_public_contacts
from .enrich import ai_categorize
from .emailer import send_lead_report

app = FastAPI(title="LEADFORGE AI", version="1.0.0", description="Evidence-first business lead discovery and verification")

@app.on_event("startup")
def startup():
    init_db()

@app.get("/api/health")
def health():
    return {"ok": True, "service": "LEADFORGE AI"}

@app.get("/api/config/status")
def config_status():
    s = get_settings()
    search_key = s.tavily_api_key if s.search_provider == "tavily" else s.serpapi_api_key
    ai_key = {"openai":s.openai_api_key,"anthropic":s.anthropic_api_key,"gemini":s.gemini_api_key}.get(s.ai_provider, "")
    return {"search_provider":s.search_provider,"search_configured":bool(search_key),
            "ai_provider":s.ai_provider,"ai_configured":bool(ai_key),
            "email_configured":all([s.smtp_host,s.smtp_username,s.smtp_password,s.smtp_from,s.report_recipient]),
            "email_recipient":s.report_recipient or None}

@app.post("/api/leads/run")
async def run_leads(req: LeadRunRequest, db: Session = Depends(get_db)):
    query = f"{req.category} businesses companies {req.full_location} {req.keywords} official website contact email"
    try:
        results = await search_web(query, req.limit)
    except SearchConfigurationError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(502, f"Search provider failed: {type(e).__name__}")
    saved = []
    for item in results[:req.limit]:
        source = item.get("url", "")
        parsed = urlparse(source)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            continue
        domain = parsed.netloc.lower().removeprefix("www.")
        directory_hosts = ("google.com", "yelp.com", "facebook.com", "instagram.com", "linkedin.com", "yellowpages.com", "mapquest.com", "tripadvisor.com", "clutch.co", "glassdoor.com", "indeed.com", "crunchbase.com")
        if any(domain == host or domain.endswith("." + host) for host in directory_hosts):
            continue
        title = (item.get("title") or domain).strip()[:240]
        snippet = item.get("content", "")
        website = f"{parsed.scheme}://{parsed.netloc}"
        if db.query(Lead).filter(Lead.source_url == source).first():
            continue
        website_ok = await check_website(website)
        contacts = await discover_public_contacts(website) if website_ok else {"email": None, "phone": None, "evidence": "", "pages_checked": []}
        # Prefer a role-based address published on the company's own website.
        # Only an address published on the same business website can qualify for verified_contact.
        email = contacts["email"]
        syntax_ok, mx_ok = check_email(email)
        status = verification_status(bool(contacts["email"]), website_ok, syntax_ok, mx_ok)
        category = await ai_categorize(title, snippet, req.category)
        confidence = round(0.2 + 0.3*website_ok + (0.25*syntax_ok + 0.25*mx_ok if email else 0), 2)
        evidence = (snippet + "\nOfficial-site contact evidence:\n" + contacts["evidence"])[:5000]
        lead = Lead(company=title, domain=domain, website=website, email=email, phone=contacts["phone"], category=category,
                    location=req.full_location, source_url=source, evidence=evidence, status=status,
                    website_ok=website_ok, email_syntax_ok=syntax_ok, mx_ok=mx_ok, confidence=confidence)
        db.add(lead)
        saved.append(lead)
    db.commit()
    rows = [{"id":x.id,"company":x.company,"domain":x.domain,"website":x.website,"email":x.email,"phone":x.phone,
             "category":x.category,"location":x.location,"source_url":x.source_url,"evidence":x.evidence,
             "status":x.status,"website_ok":x.website_ok,"email_syntax_ok":x.email_syntax_ok,
             "mx_ok":x.mx_ok,"confidence":x.confidence} for x in saved]
    emailed = False
    email_setup_required = False
    if req.send_email and rows:
        s = get_settings()
        email_ready = all([s.smtp_host, s.smtp_username, s.smtp_password, s.smtp_from, s.report_recipient])
        if email_ready:
            try:
                send_lead_report(rows)
                emailed = True
            except Exception as e:
                raise HTTPException(500, f"Leads saved but email delivery failed: {e}")
        else:
            email_setup_required = True
    return {"query":query,"found":len(results),"saved":len(rows),"emailed":emailed,
            "email_setup_required":email_setup_required,"leads":rows}

@app.get("/api/leads")
def list_leads(status: str | None = None, category: str | None = None,
               limit: int = Query(100, ge=1, le=1000), db: Session = Depends(get_db)):
    q = db.query(Lead)
    if status:
        q = q.filter(Lead.status == status)
    if category:
        q = q.filter(Lead.category.ilike(f"%{category}%"))
    return [{"id":x.id,"company":x.company,"domain":x.domain,"website":x.website,"email":x.email,
             "category":x.category,"location":x.location,"source_url":x.source_url,"status":x.status,
             "website_ok":x.website_ok,"email_syntax_ok":x.email_syntax_ok,"mx_ok":x.mx_ok,
             "confidence":x.confidence,"created_at":x.created_at.isoformat()} for x in q.order_by(desc(Lead.created_at)).limit(limit)]

@app.get("/api/leads/export.csv")
def export_csv(db: Session = Depends(get_db)):
    leads = db.query(Lead).order_by(desc(Lead.created_at)).all()
    out = io.StringIO()
    fields = ["company","domain","website","email","phone","category","location","source_url","status","confidence","evidence"]
    writer = csv.DictWriter(out, fieldnames=fields)
    writer.writeheader()
    for x in leads:
        writer.writerow({k:getattr(x,k) for k in fields})
    return StreamingResponse(iter([out.getvalue()]), media_type="text/csv",
        headers={"Content-Disposition":"attachment; filename=leadforge-leads.csv"})

@app.post("/api/reports/email")
def email_report(db: Session = Depends(get_db)):
    leads = db.query(Lead).order_by(desc(Lead.created_at)).all()
    rows = [{"company":x.company,"category":x.category,"location":x.location,"website":x.website,
             "email":x.email,"phone":x.phone,"status":x.status,"confidence":x.confidence,
             "source_url":x.source_url,"evidence":x.evidence} for x in leads]
    try:
        send_lead_report(rows)
    except Exception as e:
        raise HTTPException(400, str(e))
    return {"sent":True,"count":len(rows)}

@app.get("/", response_class=HTMLResponse)
def dashboard():
    return HTMLResponse("""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>LEADFORGE AI — Lead Intelligence</title><style>
:root{color-scheme:dark;font-family:Inter,ui-sans-serif,system-ui;background:#080b12;color:#edf2ff;--panel:#101827;--line:#25344a;--muted:#91a0b7;--accent:#8b5cf6;--green:#34d399}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 10% 0%,#1b1740 0,transparent 35%),#080b12}
.shell{max-width:1380px;margin:auto;padding:28px}.top{display:flex;align-items:center;justify-content:space-between;gap:16px;margin-bottom:26px}
.brand{display:flex;align-items:center;gap:12px}.logo{width:42px;height:42px;border-radius:13px;background:linear-gradient(135deg,#8b5cf6,#4f46e5);display:grid;place-items:center;font-size:22px;font-weight:900}
h1{font-size:20px;letter-spacing:1.8px;margin:0}.sub{font-size:12px;color:var(--muted);margin-top:4px}.topright{display:flex;gap:10px;align-items:center}
.status{font-size:12px;border:1px solid #235443;color:#86efac;background:#0d241d;padding:8px 12px;border-radius:30px}
a{color:#c4b5fd;text-decoration:none}a:hover{text-decoration:underline}
.btn{border:0;background:linear-gradient(135deg,#8b5cf6,#6d28d9);color:white;font-weight:750;padding:12px 16px;border-radius:10px;cursor:pointer}
.btn.secondary{background:#202c40;border:1px solid var(--line)}.btn:disabled{opacity:.55;cursor:wait}
.grid{display:grid;grid-template-columns:minmax(0,1.65fr) minmax(290px,.8fr);gap:18px}
.panel{background:linear-gradient(180deg,#121c2c,#0e1623);border:1px solid var(--line);border-radius:17px;padding:20px;box-shadow:0 14px 45px #0002}
.panel h2{font-size:16px;margin:0 0 7px}.hint{font-size:12px;color:var(--muted);line-height:1.6;margin:0 0 18px}
.section-title{display:flex;align-items:center;gap:9px;margin-bottom:15px}.num{width:24px;height:24px;border-radius:8px;background:#2c2350;color:#d8b4fe;display:grid;place-items:center;font-size:12px;font-weight:800}
.fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:13px}.field{display:flex;flex-direction:column;gap:7px}.field.full{grid-column:1/-1}
label{font-size:12px;color:#bdc8da;font-weight:650}input,select{width:100%;min-width:0;background:#09111e;border:1px solid #314158;border-radius:9px;color:#f4f7ff;padding:12px;font:inherit;font-size:13px;outline:none}
input:focus,select:focus{border-color:#9b7af8;box-shadow:0 0 0 3px #8b5cf622}input::placeholder{color:#64748b}
.actions{display:flex;align-items:center;gap:12px;margin-top:18px;flex-wrap:wrap}.check{display:flex;align-items:center;gap:8px;color:var(--muted);font-size:12px}.check input{width:auto}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:18px 0}.stat{padding:16px;border:1px solid var(--line);border-radius:13px;background:#101827}.stat span{display:block;color:var(--muted);font-size:12px}.stat b{display:block;font-size:25px;margin-top:7px}
.integration{display:flex;justify-content:space-between;align-items:center;padding:12px 0;border-bottom:1px solid #263449;gap:10px}.integration:last-child{border:0}.integration strong{font-size:13px}.integration small{display:block;color:var(--muted);margin-top:4px;font-size:11px}
.tag{font-size:10px;padding:5px 8px;border-radius:30px;white-space:nowrap}.ok{color:#86efac;background:#0d3024}.missing{color:#fbbf24;background:#34260e}
.notice{font-size:12px;line-height:1.6;color:#cbd5e1;background:#111c2c;border:1px solid #30415a;padding:12px;border-radius:10px;margin-top:14px}
.tablepanel{margin-top:18px}.tablehead{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:14px}.tablewrap{overflow:auto}table{width:100%;border-collapse:collapse;min-width:920px}th,td{text-align:left;padding:13px 11px;border-bottom:1px solid #243247;font-size:12px}th{color:#9baac0;font-weight:650}td{color:#e1e8f5}.pill{padding:5px 8px;border-radius:20px;background:#1e3047;font-size:10px}.muted{color:var(--muted)}
#msg{font-size:12px;color:#c4b5fd;min-height:20px;margin:12px 0 0}
@media(max-width:900px){.grid{grid-template-columns:1fr}.shell{padding:16px}}
@media(max-width:560px){.fields{grid-template-columns:1fr}.field.full{grid-column:auto}.top{align-items:flex-start}.topright{flex-direction:column;align-items:flex-end}.stats{gap:8px}.stat{padding:12px}.stat b{font-size:21px}.panel{padding:16px}}
</style></head><body><main class="shell">
<header class="top"><div class="brand"><div class="logo">◈</div><div><h1>LEADFORGE AI</h1><div class="sub">Business discovery · enrichment · evidence verification</div></div></div>
<div class="topright"><span class="status">● SYSTEM ONLINE</span><a class="btn secondary" href="/api/leads/export.csv">Export CSV ↓</a></div></header>
<div class="grid"><section class="panel"><div class="section-title"><span class="num">01</span><h2>Build your lead search</h2></div>
<p class="hint">Choose an industry, target country and city. LEADFORGE searches public business sources and checks each business website and published contact details.</p>
<form id="search"><div class="fields">
<div class="field full"><label>BUSINESS CATEGORY</label><select name="category" id="category"><option value="Digital marketing agencies">Digital marketing agencies</option><option value="Software houses and IT services">Software houses / IT services</option><option value="Web development agencies">Web development agencies</option><option value="E-commerce stores">E-commerce stores</option><option value="Real estate agencies">Real estate agencies</option><option value="Construction companies">Construction companies</option><option value="Restaurants and cafes">Restaurants / cafes</option><option value="Manufacturers and factories">Manufacturers / factories</option><option value="Wholesalers and distributors">Wholesalers / distributors</option><option value="Clinics and healthcare businesses">Clinics / healthcare</option><option value="Law firms">Law firms</option><option value="Accounting firms">Accounting firms</option><option value="Education and training institutes">Education / training</option><option value="Logistics and freight companies">Logistics / freight</option><option value="Custom">Custom category…</option></select></div>
<div class="field full" id="customWrap" style="display:none"><label>CUSTOM CATEGORY</label><input id="customCategory" placeholder="e.g. solar panel installation companies"></div>
<div class="field"><label>COUNTRY</label><input name="country" value="Pakistan" placeholder="e.g. Pakistan" required></div>
<div class="field"><label>CITY</label><input name="city" value="Lahore" placeholder="e.g. Lahore"></div>
<div class="field"><label>STATE / PROVINCE / REGION</label><input name="region" placeholder="e.g. Punjab"></div>
<div class="field"><label>MAXIMUM RESULTS</label><select name="limit"><option>10</option><option selected>20</option><option>30</option><option>50</option><option>100</option></select></div>
<div class="field full"><label>EXTRA KEYWORDS (OPTIONAL)</label><input name="keywords" placeholder="e.g. B2B, Shopify, exporter, 10+ employees"></div>
</div><div class="actions"><button class="btn" id="findBtn">⌕ &nbsp; Find & verify leads</button><label class="check"><input type="checkbox" name="send_email" checked> Email report after search (when SMTP is configured)</label></div><p id="msg">Set up a search provider API key to start discovering real leads.</p></form></section>
<aside class="panel"><div class="section-title"><span class="num">02</span><h2>API & integrations</h2></div><p class="hint">Provider connection status. API secrets are managed in Vercel Environment Variables, never stored in this page.</p>
<div class="integration"><div><strong>Search API</strong><small id="searchProvider">Checking provider…</small></div><span id="searchStatus" class="tag missing">Checking</span></div>
<div class="integration"><div><strong>AI enrichment</strong><small id="aiProvider">Checking provider…</small></div><span id="aiStatus" class="tag missing">Checking</span></div>
<div class="integration"><div><strong>Email reports</strong><small>SMTP delivery</small></div><span id="emailStatus" class="tag missing">Checking</span></div>
<div class="notice" id="apiHint">Loading API configuration…</div>
<div style="display:flex;gap:9px;flex-wrap:wrap;margin-top:14px"><a class="btn" target="_blank" rel="noopener" href="https://vercel.com/syedbilal002s-projects/leadforge-ai/settings/environment-variables">Configure API keys ↗</a><button class="btn secondary" type="button" id="refreshStatus">Refresh status</button></div>
<p class="hint" style="margin:12px 0 0">Supported search: Tavily, SerpAPI. Optional AI: OpenAI, Anthropic, Gemini. Email: SMTP.</p></aside></div>
<section class="stats"><div class="stat"><span>Total leads</span><b id="total">0</b></div><div class="stat"><span>Evidence verified</span><b id="verified">0</b></div><div class="stat"><span>Need review</span><b id="unverified">0</b></div></section>
<section class="panel tablepanel"><div class="tablehead"><div><h2>Lead database</h2><div class="sub">Saved businesses with source evidence and verification checks</div></div><button class="btn secondary" id="email">✉ Email report</button></div>
<div class="tablewrap"><table><thead><tr><th>BUSINESS</th><th>CATEGORY</th><th>LOCATION</th><th>WEBSITE</th><th>PUBLIC EMAIL</th><th>VERIFICATION</th><th>CONFIDENCE</th><th>SOURCE</th></tr></thead><tbody id="rows"></tbody></table></div></section>
</main><script>
function esc(v){return String(v==null?"":v).replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})}
const category=document.querySelector("#category"),customWrap=document.querySelector("#customWrap");
category.addEventListener("change",()=>{customWrap.style.display=category.value==="Custom"?"flex":"none"});
async function status(){try{let r=await fetch("/api/config/status"),d=await r.json();
document.querySelector("#searchProvider").textContent=(d.search_provider||"none").toUpperCase()+" search";
document.querySelector("#aiProvider").textContent=(d.ai_provider||"none").toUpperCase()+" model";
function badge(id,ok){let el=document.querySelector(id);el.textContent=ok?"Connected":"Not configured";el.className="tag "+(ok?"ok":"missing")}
badge("#searchStatus",d.search_configured);badge("#aiStatus",d.ai_configured);badge("#emailStatus",d.email_configured);
let missing=[];if(!d.search_configured)missing.push("Add TAVILY_API_KEY (or SERPAPI_API_KEY and set SEARCH_PROVIDER=serpapi).");
if(!d.ai_configured)missing.push("AI is optional. Add an OpenAI, Anthropic or Gemini key to enable AI enrichment.");
if(!d.email_configured)missing.push("Add SMTP_HOST, SMTP_USERNAME, SMTP_PASSWORD, SMTP_FROM and REPORT_RECIPIENT to enable email reports.");
document.querySelector("#apiHint").textContent=missing.length?missing.join(" "):"All configured integrations are connected. You can start searching. ";
}catch(e){document.querySelector("#apiHint").textContent="Could not read API configuration status."}}
async function load(){try{let r=await fetch("/api/leads"),d=await r.json();document.querySelector("#total").textContent=d.length;
document.querySelector("#verified").textContent=d.filter(x=>x.status==="verified_contact").length;
document.querySelector("#unverified").textContent=d.filter(x=>x.status!=="verified_contact").length;
document.querySelector("#rows").innerHTML=d.map(x=>"<tr><td><b>"+esc(x.company)+"</b><br><small class='muted'>"+esc(x.domain||"")+"</small></td><td>"+esc(x.category)+"</td><td>"+esc(x.location)+"</td><td>"+(x.website?"<a target='_blank' rel='noopener' href='"+esc(x.website)+"'>Open ↗</a>":"—")+"</td><td>"+esc(x.email||"—")+"</td><td><span class='pill'>"+esc(x.status)+"</span><br><small class='muted'>Site "+(x.website_ok?"✓":"×")+" · Syntax "+(x.email_syntax_ok?"✓":"×")+" · MX "+(x.mx_ok?"✓":"×")+"</small></td><td>"+Math.round(x.confidence*100)+"%</td><td><a target='_blank' rel='noopener' href='"+esc(x.source_url)+"'>Evidence ↗</a></td></tr>").join("")||"<tr><td colspan='8' class='muted'>No leads yet. Choose a category and location above to begin.</td></tr>";
}catch(e){document.querySelector("#rows").innerHTML="<tr><td colspan='8'>Could not load leads.</td></tr>"}}
document.querySelector("#search").onsubmit=async function(e){e.preventDefault();let f=new FormData(e.target),m=document.querySelector("#msg"),btn=document.querySelector("#findBtn");
let cat=category.value==="Custom"?document.querySelector("#customCategory").value.trim():category.value;if(!cat){m.textContent="Enter a custom business category.";return}
btn.disabled=true;btn.textContent="Searching public sources…";m.textContent="Searching businesses in "+[f.get("city"),f.get("region"),f.get("country")].filter(Boolean).join(", ")+" and checking evidence…";
try{let r=await fetch("/api/leads/run",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({category:cat,country:f.get("country"),city:f.get("city"),region:f.get("region"),keywords:f.get("keywords"),limit:+f.get("limit"),send_email:f.get("send_email")==="on"})});
let d=await r.json();if(!r.ok)throw Error(d.detail||"Search failed");m.textContent="Search complete: "+d.found+" results found, "+d.saved+" new leads saved. "+(d.emailed?"Report emailed.":d.email_setup_required?"Configure SMTP to enable report emails.":"");await load()
}catch(err){m.textContent=err.message}finally{btn.disabled=false;btn.textContent="⌕  Find & verify leads"}};
document.querySelector("#email").onclick=async function(){let m=document.querySelector("#msg");m.textContent="Sending report…";try{let r=await fetch("/api/reports/email",{method:"POST"}),d=await r.json();m.textContent=r.ok?"Report sent: "+d.count+" leads.":(d.detail||"Email failed")}catch(e){m.textContent="Email request failed."}};
document.querySelector("#refreshStatus").onclick=status;status();load();
</script></body></html>""")
