import csv
import io
from urllib.parse import urlparse

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, StreamingResponse
from sqlalchemy import desc, or_, func
from sqlalchemy.orm import Session

from .db import get_db, init_db
from .models import Lead
from .schemas import LeadRunRequest
from .config import get_settings
from .search import search_web
from .verify import extract_email, check_website, check_email, verification_status
from .contact import discover_public_contacts
from .enrich import ai_categorize
from .emailer import send_lead_report

app = FastAPI(
    title="LEADFORGE AI",
    version="1.1.0",
    description="Evidence-first business prospect discovery and public-contact verification",
)


@app.on_event("startup")
def startup():
    init_db()


def opportunity_score(lead: Lead) -> int:
    """Prioritize prospects with clear digital/contact gaps; not a prediction of sales."""
    score = 25
    if not lead.website:
        score += 35
    elif not lead.website_ok:
        score += 22
    if not lead.email:
        score += 20
    if not lead.phone:
        score += 10
    score += round((1 - max(0.0, min(1.0, lead.confidence or 0.0))) * 10)
    return min(100, max(0, score))


def serialize_lead(x: Lead) -> dict:
    return {
        "id": x.id,
        "company": x.company,
        "domain": x.domain,
        "website": x.website,
        "email": x.email,
        "phone": x.phone,
        "category": x.category,
        "location": x.location,
        "source_url": x.source_url,
        "evidence": x.evidence,
        "status": x.status,
        "website_ok": bool(x.website_ok),
        "email_syntax_ok": bool(x.email_syntax_ok),
        "mx_ok": bool(x.mx_ok),
        "confidence": round(float(x.confidence or 0), 2),
        "opportunity_score": opportunity_score(x),
        "created_at": x.created_at.isoformat() if x.created_at else None,
    }


@app.get("/api/health")
def health():
    return {"ok": True, "service": "LEADFORGE AI", "version": app.version}


@app.get("/api/stats")
def stats(db: Session = Depends(get_db)):
    total = db.query(func.count(Lead.id)).scalar() or 0
    verified = db.query(func.count(Lead.id)).filter(Lead.status == "verified_contact").scalar() or 0
    no_website = db.query(func.count(Lead.id)).filter(Lead.website.is_(None)).scalar() or 0
    with_email = db.query(func.count(Lead.id)).filter(Lead.email.is_not(None)).scalar() or 0
    with_phone = db.query(func.count(Lead.id)).filter(Lead.phone.is_not(None)).scalar() or 0
    with_contact = db.query(func.count(Lead.id)).filter(or_(Lead.email.is_not(None), Lead.phone.is_not(None))).scalar() or 0
    return {
        "total": total,
        "verified": verified,
        "needs_review": total - verified,
        "no_website": no_website,
        "with_email": with_email,
        "with_phone": with_phone,
        "with_contact": with_contact,
    }


@app.post("/api/leads/run")
async def run_leads(req: LeadRunRequest, db: Session = Depends(get_db)):
    query = f"{req.category} businesses companies {req.full_location} {req.keywords} official website contact email"
    try:
        results = await search_web(query, req.limit, req.country)
    except Exception as exc:
        raise HTTPException(502, f"Public search temporarily unavailable: {type(exc).__name__}. Retry shortly.") from exc

    saved = []
    skipped = 0
    for item in results[:req.limit]:
        source = item.get("url", "")
        parsed = urlparse(source)
        if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
            skipped += 1
            continue
        domain = parsed.hostname.lower().removeprefix("www.")
        directory_hosts = (
            "google.com", "yelp.com", "facebook.com", "instagram.com", "linkedin.com",
            "yellowpages.com", "mapquest.com", "tripadvisor.com", "clutch.co",
            "glassdoor.com", "indeed.com", "crunchbase.com",
        )
        is_directory = any(domain == host or domain.endswith("." + host) for host in directory_hosts)
        title = (item.get("title") or domain).strip()[:240]
        snippet = item.get("content", "") or ""
        business_domain = None if is_directory else domain
        website = None if is_directory else f"{parsed.scheme}://{parsed.netloc}"
        duplicate_query = db.query(Lead)
        duplicate = (
            duplicate_query.filter(Lead.domain == business_domain).first()
            if business_domain
            else duplicate_query.filter(Lead.source_url == source).first()
        )
        if duplicate:
            skipped += 1
            continue

        website_ok = await check_website(website) if website else False
        contacts = (
            await discover_public_contacts(website)
            if website_ok and website
            else {"email": None, "phone": None, "evidence": "", "pages_checked": []}
        )
        email = contacts["email"] or extract_email(snippet)
        syntax_ok, mx_ok = check_email(email)
        status = verification_status(bool(contacts["email"]), website_ok, syntax_ok, mx_ok)
        category = await ai_categorize(title, snippet, req.category)
        confidence = round(
            0.2 + 0.3 * website_ok + (0.25 * syntax_ok + 0.25 * mx_ok if email else 0), 2
        )
        evidence = (snippet + "\nOfficial-site contact evidence:\n" + contacts["evidence"])[:5000]
        lead = Lead(
            company=title,
            domain=business_domain,
            website=website,
            email=email,
            phone=contacts["phone"],
            category=category,
            location=req.full_location,
            source_url=source,
            evidence=evidence,
            status=status,
            website_ok=website_ok,
            email_syntax_ok=syntax_ok,
            mx_ok=mx_ok,
            confidence=confidence,
        )
        db.add(lead)
        saved.append(lead)

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(500, "Could not save leads. Check database configuration and retry.")
    rows = [serialize_lead(x) for x in saved]
    emailed = False
    email_setup_required = False
    if req.send_email and rows:
        settings = get_settings()
        email_ready = all([
            settings.smtp_host, settings.smtp_username, settings.smtp_password,
            settings.smtp_from, settings.report_recipient,
        ])
        if email_ready:
            try:
                send_lead_report(rows)
                emailed = True
            except Exception as exc:
                raise HTTPException(500, f"Leads saved but email delivery failed: {type(exc).__name__}")
        else:
            email_setup_required = True

    return {
        "query": query,
        "found": len(results),
        "saved": len(rows),
        "skipped": skipped,
        "emailed": emailed,
        "email_setup_required": email_setup_required,
        "leads": rows,
    }


@app.get("/api/leads")
def list_leads(
    status: str | None = None,
    category: str | None = None,
    q: str | None = None,
    sort: str = Query("newest", pattern="^(newest|opportunity|confidence|company)$"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    query = db.query(Lead)
    if status:
        query = query.filter(Lead.status == status)
    if category:
        query = query.filter(Lead.category.ilike(f"%{category}%"))
    if q:
        term = f"%{q.strip()}%"
        query = query.filter(or_(
            Lead.company.ilike(term), Lead.domain.ilike(term), Lead.email.ilike(term),
            Lead.phone.ilike(term), Lead.location.ilike(term), Lead.category.ilike(term),
        ))
    if sort == "company":
        query = query.order_by(Lead.company.asc())
    elif sort == "confidence":
        query = query.order_by(Lead.confidence.desc())
    else:
        query = query.order_by(desc(Lead.created_at))
    rows = query.offset(offset).limit(limit).all()
    serialized = [serialize_lead(x) for x in rows]
    if sort == "opportunity":
        serialized.sort(key=lambda row: row["opportunity_score"], reverse=True)
    return serialized


@app.get("/api/leads/export.csv")
def export_csv(db: Session = Depends(get_db)):
    leads = db.query(Lead).order_by(desc(Lead.created_at)).all()
    out = io.StringIO()
    fields = [
        "company", "domain", "website", "email", "phone", "category", "location",
        "source_url", "status", "confidence", "opportunity_score", "evidence",
    ]
    writer = csv.DictWriter(out, fieldnames=fields)
    writer.writeheader()
    for lead in leads:
        row = serialize_lead(lead)
        writer.writerow({key: row.get(key) for key in fields})
    return StreamingResponse(
        iter([out.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=leadforge-leads.csv"},
    )


@app.post("/api/reports/email")
def email_report(db: Session = Depends(get_db)):
    leads = db.query(Lead).order_by(desc(Lead.created_at)).all()
    rows = [serialize_lead(x) for x in leads]
    try:
        send_lead_report(rows)
    except Exception as exc:
        raise HTTPException(400, str(exc))
    return {"sent": True, "count": len(rows)}


@app.get("/", response_class=HTMLResponse)
def dashboard():
    return HTMLResponse(r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#080b12"><title>LEADFORGE — Prospect Intelligence</title>
<style>
:root{font-family:Inter,ui-sans-serif,system-ui,-apple-system,sans-serif;color:#eef2ff;background:#080b12;font-synthesis:none;--panel:#101827;--line:#243247;--muted:#91a0b7;--accent:#a78bfa;--green:#34d399;--amber:#fbbf24}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 8% -8%,#34205b 0,transparent 33%),radial-gradient(ellipse at 95% 0,#102b43 0,transparent 28%),#080b12;min-height:100vh}
button,input,select{font:inherit}.shell{max-width:1500px;margin:auto;padding:28px 34px 48px}.top{display:flex;align-items:center;justify-content:space-between;gap:20px;margin-bottom:28px}
.brand{display:flex;align-items:center;gap:13px}.logo{width:46px;height:46px;border-radius:15px;background:linear-gradient(145deg,#a78bfa,#5b21b6);display:grid;place-items:center;box-shadow:0 8px 30px #8b5cf655;font-size:25px;font-weight:900}
h1{font-size:19px;letter-spacing:2.5px;margin:0;font-weight:850}.eyebrow{font-size:10px;letter-spacing:2px;color:#a78bfa;font-weight:800;margin-bottom:4px}.sub{font-size:12px;color:var(--muted);margin-top:5px}.topright{display:flex;align-items:center;gap:10px}.live{font-size:11px;color:#86efac;border:1px solid #235443;background:#0d241d;padding:9px 12px;border-radius:30px}
.btn{border:1px solid transparent;background:linear-gradient(135deg,#8b5cf6,#6d28d9);color:white;font-weight:750;padding:11px 15px;border-radius:10px;cursor:pointer;text-decoration:none;font-size:12px;display:inline-flex;align-items:center;justify-content:center;gap:7px}
.btn:hover{filter:brightness(1.12);text-decoration:none}.btn.secondary{background:#172235;border-color:#314158;color:#dbe5f5}.btn:disabled{opacity:.55;cursor:wait}
.layout{display:grid;grid-template-columns:minmax(0,1.45fr) minmax(300px,.75fr);gap:18px}.panel{background:linear-gradient(160deg,#131e30,#0e1623);border:1px solid var(--line);border-radius:18px;padding:21px;box-shadow:0 18px 55px #0003}
.heading{display:flex;align-items:center;gap:10px;margin-bottom:7px}.number{width:27px;height:27px;border-radius:8px;background:#2b2050;color:#d8b4fe;display:grid;place-items:center;font-size:11px;font-weight:900}
h2{font-size:15px;margin:0}.hint{font-size:12px;color:var(--muted);line-height:1.65;margin:0 0 19px}.fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:13px}.field{display:flex;flex-direction:column;gap:7px;min-width:0}.field.full{grid-column:1/-1}
label{font-size:10px;letter-spacing:1px;color:#aab8cc;font-weight:800}.control{width:100%;background:#09111e;border:1px solid #2d3c53;border-radius:10px;color:#f4f7ff;padding:12px 13px;font-size:13px;outline:none;min-width:0}.control:focus{border-color:#a78bfa;box-shadow:0 0 0 3px #8b5cf622}.control::placeholder{color:#62728a}
.actions{display:flex;align-items:center;gap:14px;flex-wrap:wrap;margin-top:18px}.check{display:flex;align-items:center;gap:8px;color:var(--muted);font-size:11px;letter-spacing:0;font-weight:500}.check input{accent-color:#8b5cf6}
#msg{font-size:12px;line-height:1.55;color:#c4b5fd;min-height:19px;margin:13px 0 0}.progress{height:3px;border-radius:8px;background:#202d42;overflow:hidden;margin-top:7px;display:none}.progress i{display:block;width:35%;height:100%;background:linear-gradient(90deg,#8b5cf6,#34d399);animation:slide 1.1s infinite ease-in-out}@keyframes slide{from{transform:translateX(-120%)}to{transform:translateX(350%)}}
.sidehead{display:flex;align-items:center;justify-content:space-between;margin-bottom:15px}.keyless{font-size:10px;color:#86efac;background:#0d3024;border:1px solid #1d5943;padding:6px 9px;border-radius:20px}
.feature{display:flex;gap:11px;padding:13px 0;border-bottom:1px solid #243247}.feature:last-of-type{border:0}.feature-icon{width:31px;height:31px;flex:0 0 31px;border-radius:9px;background:#202b42;display:grid;place-items:center;color:#c4b5fd;font-weight:800}.feature strong{font-size:12px;display:block}.feature small{display:block;color:var(--muted);font-size:11px;line-height:1.5;margin-top:4px}
.callout{margin-top:15px;border:1px solid #35435a;background:#111c2c;padding:12px;border-radius:11px;color:#b9c6d9;font-size:11px;line-height:1.6}.callout b{color:#e9d5ff}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:18px 0}.stat{position:relative;overflow:hidden;padding:16px 17px;border:1px solid var(--line);border-radius:14px;background:linear-gradient(145deg,#121d2d,#0e1623)}.stat:after{content:"";position:absolute;width:70px;height:70px;border-radius:50%;background:#8b5cf614;right:-20px;top:-25px}.stat span{display:block;color:var(--muted);font-size:11px}.stat b{display:block;font-size:27px;letter-spacing:-1px;margin-top:8px}.stat em{font-size:10px;color:#71829a;font-style:normal}
.tablepanel{padding:20px 0 0}.tabletop{display:flex;justify-content:space-between;align-items:center;gap:14px;padding:0 20px 16px}.tabletools{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.searchbox{width:220px}.mini{background:#0a1321;border:1px solid #2d3c53;color:#e7edf8;border-radius:9px;padding:9px 10px;font-size:11px;max-width:180px}.tablewrap{overflow:auto;border-top:1px solid #243247}table{width:100%;border-collapse:collapse;min-width:1020px}th,td{text-align:left;padding:13px 12px;border-bottom:1px solid #202d40;font-size:11px;vertical-align:middle}th{color:#8091aa;font-size:9px;letter-spacing:1px;font-weight:850;background:#0e1725;position:sticky;top:0}td{color:#dce5f3}tbody tr:hover{background:#18243a}.company{font-weight:750;color:#f2f5fc}.subcell{font-size:10px;color:#7f91aa;margin-top:4px}.pill{display:inline-block;padding:5px 8px;border-radius:20px;font-size:9px;font-weight:800;white-space:nowrap}.verified{color:#86efac;background:#0d3024}.review{color:#fcd34d;background:#392b10}.score{font-weight:850;color:#d8b4fe}.muted{color:var(--muted)}a{color:#c4b5fd;text-decoration:none}a:hover{text-decoration:underline}
.tablefoot{display:flex;justify-content:space-between;align-items:center;padding:13px 20px;color:var(--muted);font-size:11px}.empty{text-align:center;padding:35px!important;color:#8292aa}.footnote{font-size:10px;color:#63748d;margin-top:14px;line-height:1.6}
@media(max-width:950px){.layout{grid-template-columns:1fr}.shell{padding:20px}.stats{grid-template-columns:repeat(2,1fr)}}
@media(max-width:560px){.shell{padding:14px}.top{align-items:flex-start}.topright{flex-direction:column;align-items:flex-end}.fields{grid-template-columns:1fr}.field.full{grid-column:auto}.panel{padding:16px}.tabletop{align-items:flex-start;flex-direction:column}.tabletools{width:100%}.searchbox{width:100%;flex:1}.stats{gap:8px}.stat{padding:12px}.stat b{font-size:23px}.live{display:none}}
</style></head><body><main class="shell">
<header class="top"><div class="brand"><div class="logo">◈</div><div><div class="eyebrow">PROSPECT INTELLIGENCE PLATFORM</div><h1>LEADFORGE</h1><div class="sub">Discover. Verify. Prioritize. Grow.</div></div></div><div class="topright"><span class="live">● ALL SYSTEMS OPERATIONAL</span><a class="btn secondary" href="/api/leads/export.csv">↓ Export CSV</a></div></header>
<div class="layout"><section class="panel"><div class="heading"><span class="number">01</span><h2>Build a prospect search</h2></div><p class="hint">Define the businesses you want to reach. LEADFORGE searches public sources, checks official websites and collects contact details published for business enquiries.</p>
<form id="search"><div class="fields">
<div class="field full"><label>INDUSTRY / BUSINESS TYPE</label><select class="control" name="category" id="category"><option>Digital marketing agencies</option><option>Software houses and IT services</option><option>Web development agencies</option><option>E-commerce stores</option><option>Real estate agencies</option><option>Construction companies</option><option>Restaurants and cafes</option><option>Manufacturers and factories</option><option>Wholesalers and distributors</option><option>Clinics and healthcare businesses</option><option>Law firms</option><option>Accounting firms</option><option>Education and training institutes</option><option>Logistics and freight companies</option><option>Beauty salons and cosmetics</option><option>Fashion brands and clothing stores</option><option>Furniture and home decor</option><option>Automotive dealers and workshops</option><option>Hotels and travel agencies</option><option>Financial and insurance services</option><option>Agriculture and food suppliers</option><option>Events and wedding businesses</option><option>Security and facility services</option><option>Any industry / General businesses</option><option value="Custom">＋ Custom industry</option></select></div>
<div class="field full" id="customWrap" style="display:none"><label>YOUR CUSTOM INDUSTRY</label><input class="control" id="customCategory" placeholder="e.g. solar installation companies"></div>
<div class="field"><label>COUNTRY / MARKET</label><select class="control" name="country" id="country" required><option value="Pakistan" selected>🇵🇰 Pakistan</option><option value="United Kingdom">🇬🇧 United Kingdom</option><option value="United States">🇺🇸 United States</option><option value="India">🇮🇳 India</option><option value="United Arab Emirates">🇦🇪 UAE</option><option value="Canada">🇨🇦 Canada</option><option value="Australia">🇦🇺 Australia</option><option value="Saudi Arabia">🇸🇦 Saudi Arabia</option><option value="Germany">🇩🇪 Germany</option><option value="France">🇫🇷 France</option><option value="Singapore">🇸🇬 Singapore</option><option value="Worldwide">🌍 Worldwide</option></select></div><div class="field"><label>CITY</label><input class="control" name="city" value="Lahore" placeholder="e.g. London, New York, Mumbai"></div>
<div class="field"><label>PROVINCE / REGION</label><input class="control" name="region" value="Punjab"></div><div class="field"><label>RESULT LIMIT</label><select class="control" name="limit"><option>10</option><option selected>20</option><option>30</option><option>50</option><option>100</option></select></div>
<div class="field full"><label>QUALIFIERS / BUYING SIGNALS (OPTIONAL)</label><input class="control" name="keywords" placeholder="e.g. outdated website, no online booking, Shopify, exporter"></div>
</div><div class="actions"><button class="btn" id="findBtn" type="submit">⌕ &nbsp; Discover prospects</button><label class="check"><input type="checkbox" name="send_email"> Send email report (SMTP required)</label></div><div id="msg">Ready to search. No search API key required.</div><div class="progress" id="progress"><i></i></div></form></section>
<aside class="panel"><div class="sidehead"><div class="heading" style="margin:0"><span class="number">02</span><h2>Discovery engine</h2></div><span class="keyless">NO API KEY</span></div>
<div class="feature"><span class="feature-icon">⌕</span><div><strong>Public web discovery</strong><small>DuckDuckGo with Bing RSS fallback. Results are sourced, not fabricated.</small></div></div>
<div class="feature"><span class="feature-icon">◎</span><div><strong>Website & contact checks</strong><small>Checks reachability, public role emails, phone numbers and MX records.</small></div></div>
<div class="feature"><span class="feature-icon">↗</span><div><strong>Opportunity prioritization</strong><small>Ranks digital/contact gaps so the strongest prospects are easier to review.</small></div></div>
<div class="feature"><span class="feature-icon">⇩</span><div><strong>Export-ready pipeline</strong><small>Filter, sort and export your prospect list to CSV.</small></div></div>
<div class="callout"><b>Evidence-first:</b> directory-only results remain unverified prospects. A syntax/MX check does not prove mailbox ownership or deliverability.</div></aside></div>
<section class="stats"><div class="stat"><span>ALL PROSPECTS</span><b id="total">0</b><em>Saved in your database</em></div><div class="stat"><span>CONTACT VERIFIED</span><b id="verified">0</b><em>All contact checks passed</em></div><div class="stat"><span>NO OFFICIAL WEBSITE</span><b id="noWebsite">0</b><em>Potential digital gap</em></div><div class="stat"><span>PUBLIC CONTACTS</span><b id="contacts">0</b><em>Phone or email found</em></div></section>
<section class="panel tablepanel"><div class="tabletop"><div><div class="heading" style="margin-bottom:4px"><span class="number">03</span><h2>Prospect database</h2></div><div class="sub">Review the evidence and prioritize your next outreach.</div></div><div class="tabletools"><input class="mini searchbox" id="filter" placeholder="Search company, email, city…"><select class="mini" id="status"><option value="">All statuses</option><option value="verified_contact">Verified contact</option><option value="unverified">Needs review</option></select><select class="mini" id="sort"><option value="newest">Newest first</option><option value="opportunity">Best opportunity</option><option value="confidence">Highest confidence</option><option value="company">Company A–Z</option></select></div></div>
<div class="tablewrap"><table><thead><tr><th>BUSINESS</th><th>INDUSTRY</th><th>LOCATION</th><th>WEBSITE</th><th>PUBLIC EMAIL</th><th>PHONE</th><th>STATUS</th><th>OPPORTUNITY</th><th>SOURCE</th></tr></thead><tbody id="rows"><tr><td colspan="9" class="empty">No prospects saved yet. Run your first search above.</td></tr></tbody></table></div>
<div class="tablefoot"><span id="shown">0 prospects</span><span>CSV export includes all saved records</span></div></section>
<p class="footnote">Use public business information responsibly. Respect website terms, robots.txt, privacy requirements and opt-out requests. Opportunity score is a heuristic for review priority, not a guarantee of conversion.</p>
</main><script>
const $=s=>document.querySelector(s);const category=$("#category"),customWrap=$("#customWrap");let leads=[];
function esc(v){return String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
category.addEventListener("change",()=>customWrap.style.display=category.value==="Custom"?"flex":"none");
const country=$("#country"),cityInput=document.querySelector("[name=city]"),regionInput=document.querySelector("[name=region]");country.addEventListener("change",()=>{cityInput.value="";regionInput.value="";cityInput.placeholder=country.value==="Worldwide"?"Optional city or leave blank":"Enter a city in "+country.value;});
function render(){const term=$("#filter").value.trim().toLowerCase(),status=$("#status").value,sort=$("#sort").value;let rows=leads.filter(x=>(!status||x.status===status)&&(!term||[x.company,x.email,x.phone,x.location,x.category,x.domain].some(v=>String(v||"").toLowerCase().includes(term))));if(sort==="opportunity")rows.sort((a,b)=>b.opportunity_score-a.opportunity_score);if(sort==="confidence")rows.sort((a,b)=>b.confidence-a.confidence);if(sort==="company")rows.sort((a,b)=>a.company.localeCompare(b.company));
$("#rows").innerHTML=rows.map(x=>"<tr><td><div class='company'>"+esc(x.company)+"</div><div class='subcell'>"+esc(x.domain||"Directory / social listing")+"</div></td><td>"+esc(x.category)+"</td><td>"+esc(x.location)+"</td><td>"+(x.website?"<a target='_blank' rel='noopener noreferrer' href='"+esc(x.website)+"'>Open ↗</a>":"<span class='muted'>Not found</span>")+"</td><td>"+(x.email?"<a href='mailto:"+esc(x.email)+"'>"+esc(x.email)+"</a>":"—")+"</td><td>"+esc(x.phone||"—")+"</td><td><span class='pill "+(x.status==="verified_contact"?"verified":"review")+"'>"+(x.status==="verified_contact"?"VERIFIED":"REVIEW")+"</span><div class='subcell'>Site "+(x.website_ok?"✓":"—")+" · MX "+(x.mx_ok?"✓":"—")+"</div></td><td><span class='score'>"+x.opportunity_score+"/100</span></td><td><a target='_blank' rel='noopener noreferrer' href='"+esc(x.source_url)+"'>Evidence ↗</a></td></tr>").join("")||"<tr><td colspan='9' class='empty'>No matching prospects. Change the filters or run another search.</td></tr>";$("#shown").textContent=rows.length+" of "+leads.length+" prospects"}
async function load(){try{const [a,b]=await Promise.all([fetch("/api/leads?limit=1000"),fetch("/api/stats")]);if(!a.ok||!b.ok)throw Error("API unavailable");leads=await a.json();const s=await b.json();$("#total").textContent=s.total;$("#verified").textContent=s.verified;$("#noWebsite").textContent=s.no_website;$("#contacts").textContent=s.with_contact;render()}catch(e){$("#msg").textContent="Could not load dashboard data. Refresh the page to retry."}}
$("#search").addEventListener("submit",async e=>{e.preventDefault();const f=new FormData(e.target),btn=$("#findBtn"),msg=$("#msg");let cat=category.value==="Custom"?$("#customCategory").value.trim():category.value;if(!cat){msg.textContent="Enter a custom industry first.";return}btn.disabled=true;btn.textContent="Searching public sources…";$("#progress").style.display="block";msg.textContent="Searching "+[f.get("city"),f.get("region"),f.get("country")].filter(Boolean).join(", ")+" and checking public evidence…";
try{const r=await fetch("/api/leads/run",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({category:cat,country:f.get("country"),city:f.get("city"),region:f.get("region"),keywords:f.get("keywords"),limit:Number(f.get("limit")),send_email:f.get("send_email")==="on"})});const d=await r.json();if(!r.ok)throw Error(d.detail||"Search failed");msg.textContent="Complete · "+d.found+" results found · "+d.saved+" new prospects saved · "+d.skipped+" duplicates or invalid links skipped"+(d.email_setup_required?" · SMTP not configured":"")+(d.emailed?" · Report sent":"");await load()}catch(err){msg.textContent=err.message}finally{btn.disabled=false;btn.textContent="⌕  Discover prospects";$("#progress").style.display="none"}});
["#filter","#status","#sort"].forEach(s=>$(s).addEventListener(s==="#filter"?"input":"change",render));load();
</script></body></html>""")
