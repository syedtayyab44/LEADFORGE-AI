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
    query = f"{req.category} businesses companies {req.location} official website contact email"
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
                    location=req.location, source_url=source, evidence=evidence, status=status,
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
    return HTMLResponse("""<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
<title>LEADFORGE AI</title><style>
:root{color-scheme:dark;font-family:Inter,system-ui;background:#080b12;color:#e9eef8}
body{margin:0;padding:28px;max-width:1200px;margin:auto}header{display:flex;justify-content:space-between;align-items:center;gap:16px}
.brand{font-size:25px;font-weight:800;letter-spacing:2px}.muted{color:#94a3b8}
.panel{background:#111827;border:1px solid #263246;border-radius:16px;padding:20px;margin:20px 0}
form{display:grid;grid-template-columns:2fr 2fr 100px auto;gap:12px}
input,button{padding:13px;border-radius:9px;border:1px solid #334155;background:#0b1220;color:white}
button{background:#7c3aed;border:0;font-weight:700;cursor:pointer}button.secondary{background:#253247}
.stats{display:flex;gap:14px;flex-wrap:wrap}.stat{background:#0b1220;border:1px solid #263246;border-radius:12px;padding:14px;min-width:120px}
table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:12px;border-bottom:1px solid #263246;font-size:13px}
a{color:#a78bfa}.pill{padding:4px 8px;border-radius:20px;background:#24334a}
@media(max-width:760px){body{padding:14px}form{grid-template-columns:1fr}.scroll{overflow:auto}table{min-width:850px}}
</style></head><body>
<header><div><div class="brand">◈ LEADFORGE AI</div><div class="muted">Evidence-first lead intelligence</div></div><a href="/api/leads/export.csv">Export CSV ↓</a></header>
<section class="panel"><h2>Discover real business leads</h2><form id="search">
<input name="category" placeholder="Category (e.g. marketing agencies)" required>
<input name="location" placeholder="Location (e.g. Lahore, Pakistan)" required>
<input name="limit" type="number" min="1" max="100" value="20"><button>Find leads</button></form>
<p id="msg" class="muted">Configure your search API key and email in .env. No sample or fake leads are inserted.</p></section>
<section class="stats"><div class="stat"><div class="muted">Total leads</div><b id="total">0</b></div>
<div class="stat"><div class="muted">Evidence verified</div><b id="verified">0</b></div>
<div class="stat"><div class="muted">Unverified</div><b id="unverified">0</b></div></section>
<section class="panel"><div style="display:flex;justify-content:space-between;align-items:center"><h2>Lead database</h2>
<button class="secondary" id="email">Email CSV report</button></div><div class="scroll"><table><thead><tr>
<th>Business</th><th>Category</th><th>Website</th><th>Public email</th><th>Verification</th><th>Confidence</th><th>Source</th>
</tr></thead><tbody id="rows"></tbody></table></div></section>
<script>
function esc(v){return String(v==null?"":v).replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})}
async function load(){
 let r=await fetch("/api/leads"),d=await r.json();
 document.querySelector("#total").textContent=d.length;
 document.querySelector("#verified").textContent=d.filter(x=>x.status==="verified_contact").length;
 document.querySelector("#unverified").textContent=d.filter(x=>x.status!=="verified_contact").length;
 document.querySelector("#rows").innerHTML=d.map(function(x){
 return "<tr><td><b>"+esc(x.company)+"</b><br><small>"+esc(x.domain||"")+"</small></td><td>"+esc(x.category)+
 "</td><td>"+(x.website?"<a target='_blank' rel='noopener' href='"+esc(x.website)+"'>Open</a>":"—")+
 "</td><td>"+esc(x.email||"—")+"</td><td><span class='pill'>"+esc(x.status)+"</span><br><small>site "+(x.website_ok?"✓":"×")+
 " · syntax "+(x.email_syntax_ok?"✓":"×")+" · MX "+(x.mx_ok?"✓":"×")+"</small></td><td>"+Math.round(x.confidence*100)+
 "%</td><td><a target='_blank' rel='noopener' href='"+esc(x.source_url)+"'>Evidence</a></td></tr>"
 }).join("")
}
document.querySelector("#search").onsubmit=async function(e){
 e.preventDefault();let f=new FormData(e.target),m=document.querySelector("#msg");m.textContent="Searching public sources and verifying evidence…";
 try{let r=await fetch("/api/leads/run",{method:"POST",headers:{"Content-Type":"application/json"},
 body:JSON.stringify({category:f.get("category"),location:f.get("location"),limit:+f.get("limit"),send_email:true})});
 let d=await r.json();if(!r.ok)throw Error(d.detail||"Search failed");
 m.textContent="Found "+d.found+" results; saved "+d.saved+" new leads. "+(d.emailed?"CSV emailed.":(d.email_setup_required?"Add SMTP settings in .env to enable automatic email.":"No new rows to email."))+" Review every source before outreach.";load()
 }catch(err){m.textContent=err.message}
};
document.querySelector("#email").onclick=async function(){
 let m=document.querySelector("#msg");m.textContent="Sending report…";
 let r=await fetch("/api/reports/email",{method:"POST"}),d=await r.json();
 m.textContent=r.ok?"Report sent: "+d.count+" leads.":(d.detail||"Email failed")
};
load();
</script></body></html>""")
