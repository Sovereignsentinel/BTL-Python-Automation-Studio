"""Monitorable web application for BTL Python Automation Studio."""
from __future__ import annotations
import hmac, importlib.util, json, os, secrets, sqlite3, time, uuid
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path
from urllib.parse import urlparse
from flask import Flask, abort, flash, jsonify, redirect, render_template_string, request, send_file, session, url_for
from werkzeug.utils import secure_filename

ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("BTL_DATA_DIR", ROOT / "instance")).resolve()
EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="btl-job")
JOB_SLOTS = threading.BoundedSemaphore(10)  # 2 active workers + at most 8 waiting jobs
PAGE = r"""
<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>BTL Automation Studio</title>
<style>
:root{color-scheme:dark;--bg:#101216;--panel:#191d24;--line:#303844;--muted:#9aa5b3;--gold:#d6b56d;--white:#f4f5f7}*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--white);font:15px/1.5 system-ui,sans-serif}header{padding:22px max(20px,calc((100% - 1160px)/2));border-bottom:1px solid var(--line);font-weight:800;letter-spacing:.04em}header span,.eyebrow{color:var(--gold)}main{max-width:1160px;margin:28px auto;padding:0 20px}h1{font-size:30px;margin:5px 0}h2{font-size:19px;margin:0 0 12px}.muted,small{color:var(--muted)}.eyebrow{font-size:11px;letter-spacing:.14em;text-transform:uppercase}.metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:22px 0}.metric,.panel{background:var(--panel);border:1px solid var(--line);border-radius:13px;padding:17px}.metric strong{display:block;font-size:27px}.workflows{display:grid;grid-template-columns:1fr 1fr;gap:14px}label{display:block;font-size:13px;margin:12px 0 5px;color:#c6ced8}input,textarea{width:100%;background:#10141a;border:1px solid #3a424e;color:white;border-radius:8px;padding:10px;font:inherit}input[type=checkbox]{width:auto}textarea{min-height:84px}button{background:var(--gold);color:#171717;border:0;border-radius:8px;padding:10px 14px;font-weight:700;margin-top:13px;cursor:pointer}.job{display:grid;grid-template-columns:1.2fr .7fr 1.4fr .5fr;gap:10px;padding:13px 0;border-top:1px solid var(--line);align-items:center}.pill{border:1px solid var(--line);border-radius:20px;padding:3px 9px;font-size:12px;text-transform:capitalize}.completed{color:#8bd6a8}.failed{color:#ff9292}.running{color:var(--gold)}a{color:var(--gold)}footer{max-width:1160px;margin:30px auto;padding:0 20px 24px;color:var(--muted);font-size:12px}@media(max-width:760px){.metrics{grid-template-columns:1fr 1fr}.workflows{grid-template-columns:1fr}.job{grid-template-columns:1fr 1fr}h1{font-size:25px}}
</style></head><body><header>BTL <span>AUTOMATION STUDIO</span></header><main><div class="eyebrow">Operations dashboard</div><h1>Automation overview</h1><p class="muted">Run, monitor and review both workflows from one place.</p>
{% for m in get_flashed_messages() %}<p class="panel">{{ m }}</p>{% endfor %}
<section class="metrics"><div class="metric"><strong id="total">{{ stats.total }}</strong><small>Total jobs</small></div><div class="metric"><strong id="running">{{ stats.running }}</strong><small>Running</small></div><div class="metric"><strong id="completed">{{ stats.completed }}</strong><small>Completed</small></div><div class="metric"><strong id="failed">{{ stats.failed }}</strong><small>Failed</small></div></section>
<section class="workflows">
<div class="panel"><div class="eyebrow">Module 01</div><h2>Data Cleaner</h2><p class="muted">Normalize CSV/Excel, validate email syntax and reconcile rejected rows.</p><form method="post" action="{{ url_for('submit_cleaner') }}" enctype="multipart/form-data"><input type="hidden" name="csrf_token" value="{{ csrf }}"><label>Source file (CSV, XLSX, XLS)</label><input type="file" name="file" accept=".csv,.xlsx,.xls" required><label><input type="checkbox" name="validate_email"> Validate email addresses</label><label>Email column (required when validation is enabled)</label><input name="email_column" value="email" placeholder="email (or your source column name)"><small class="muted">The default matches the supplied test CSV. Change this to your file’s actual column name when needed.</small><label><input type="checkbox" name="deduplicate"> Remove exact duplicate rows</label><button>Queue cleaning job</button></form></div>
<div class="panel"><div class="eyebrow">Module 02</div><h2>Public Website Extractor</h2><p class="muted">Extract permitted public HTML records using CSS selectors and controlled pagination.</p><form method="post" action="{{ url_for('submit_scraper') }}"><input type="hidden" name="csrf_token" value="{{ csrf }}"><label>Public website URL</label><input name="url" type="url" placeholder="https://example.com/catalog" required><label>Item/card selector (optional)</label><input name="item_selector" placeholder="article.product"><label>Fields — one per line: name=CSS selector</label><textarea name="fields" required placeholder="title=h2 a&#10;price=.price"></textarea><label>Next-page selector (optional)</label><input name="next_selector" placeholder="a.next"><label>Maximum pages (1–100)</label><input name="max_pages" type="number" min="1" max="100" value="1"><button>Queue extraction job</button></form></div></section>
<section class="panel" style="margin-top:18px"><div class="eyebrow">Operations</div><h2>Recent jobs</h2><div id="job-list">{% for j in jobs %}<div class="job"><div><b>{{ j.module|title }}</b><br><small>{{ j.id[:8] }} · {{ j.created_at }}</small></div><div><span class="pill {{ j.status }}">{{ j.status }}</span></div><div><small>{{ j.message }}</small></div><div><a href="{{ url_for('job_detail',jid=j.id) }}">Details</a></div></div>{% else %}<p class="muted">No jobs yet.</p>{% endfor %}</div></section></main><footer>BTL RECORDS PTY LTD · Internal operator tool · Use only authorised data sources.</footer>
<script>
async function refreshJobs(){try{const r=await fetch("{{ url_for('api_jobs') }}");if(!r.ok)return;const d=await r.json();["total","running","completed","failed"].forEach(k=>document.getElementById(k).textContent=d.stats[k]);let h="";d.jobs.forEach(j=>{h+='<div class="job"><div><b>'+j.module+'</b><br><small>'+j.id.slice(0,8)+' · '+j.created_at+'</small></div><div><span class="pill '+j.status+'">'+j.status+'</span></div><div><small>'+j.message+'</small></div><div><a href="/jobs/'+j.id+'">Details</a></div></div>'});document.getElementById("job-list").innerHTML=h||'<p class="muted">No jobs yet.</p>'}catch(e){}}
setInterval(refreshJobs,3000);
</script></body></html>
"""
DETAIL = """<!doctype html><html><meta name="viewport" content="width=device-width,initial-scale=1"><title>BTL job</title><style>body{background:#101216;color:#eee;font:15px/1.6 system-ui;padding:22px}.panel{background:#191d24;border:1px solid #343b45;border-radius:12px;padding:18px;margin:14px 0;max-width:850px}a{color:#d6b56d}pre{white-space:pre-wrap;overflow-wrap:anywhere;color:#cbd3dc}</style><p><a href="/">← Dashboard</a></p><h1>Job {{ job.id[:8] }}</h1><div class="panel"><p><b>Module:</b> {{ job.module }}</p><p><b>Status:</b> {{ job.status }}</p><p><b>Created:</b> {{ job.created_at }}</p><p><b>Started:</b> {{ job.started_at or "—" }}</p><p><b>Finished:</b> {{ job.finished_at or "—" }}</p><p><b>Duration:</b> {{ job.duration_ms if job.duration_ms is not none else "—" }} ms</p><p><b>Message:</b> {{ job.message }}</p></div>{% if job.status=="completed" %}<div class="panel"><h2>Outputs</h2>{% if job.output_path %}<p><a href="{{ url_for('download_job',jid=job.id,kind='output') }}">Download output</a></p>{% endif %}{% if job.rejected_path %}<p><a href="{{ url_for('download_job',jid=job.id,kind='rejected') }}">Download rejected rows</a></p>{% endif %}{% if job.summary_path %}<p><a href="{{ url_for('download_job',jid=job.id,kind='summary') }}">Download JSON summary</a></p>{% endif %}<pre>{{ job.result_json or "" }}</pre></div>{% endif %}<div class="panel"><h2>Execution log</h2><pre>{{ job.log_text or "No log output." }}</pre></div>{% if job.status in ["queued","running"] %}<script>setTimeout(()=>location.reload(),3000)</script>{% endif %}</html>"""

def load_engine(name, relative):
    spec=importlib.util.spec_from_file_location(name, ROOT/relative)
    if not spec or not spec.loader: raise RuntimeError("Could not load processing engine")
    module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module); return module
cleaner=load_engine("btl_cleaner","01-data-cleaner/cleaner.py")
scraper=load_engine("btl_scraper","02-website-scraper/scraper.py")

def now(): return datetime.now(timezone.utc).isoformat(timespec="seconds")
def connect(path):
    db=sqlite3.connect(path,timeout=15); db.row_factory=sqlite3.Row; return db
def init_db(path):
    path.parent.mkdir(parents=True,exist_ok=True)
    with connect(path) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,module TEXT NOT NULL,status TEXT NOT NULL,created_at TEXT NOT NULL,started_at TEXT,finished_at TEXT,duration_ms INTEGER,message TEXT NOT NULL,log_text TEXT NOT NULL DEFAULT '',result_json TEXT,input_path TEXT,output_path TEXT,rejected_path TEXT,summary_path TEXT)""")
        db.execute("CREATE INDEX IF NOT EXISTS idx_jobs_created ON jobs(created_at DESC)")
def stats(path):
    with connect(path) as db: rows=db.execute("SELECT status,COUNT(*) n FROM jobs GROUP BY status").fetchall()
    counts={r["status"]:r["n"] for r in rows}
    return {k:(sum(counts.values()) if k=="total" else counts.get(k,0)) for k in ("total","running","completed","failed")}
def get_job(path,jid):
    with connect(path) as db: row=db.execute("SELECT * FROM jobs WHERE id=?",(jid,)).fetchone()
    return dict(row) if row else None
def update_job(path,jid,**values):
    cols=", ".join(k+"=?" for k in values)
    with connect(path) as db: db.execute("UPDATE jobs SET "+cols+" WHERE id=?",(*values.values(),jid))
def new_job(path,module,input_path=None):
    jid=uuid.uuid4().hex
    with connect(path) as db: db.execute("INSERT INTO jobs(id,module,status,created_at,message,input_path) VALUES(?,?,?,?,?,?)",(jid,module,"queued",now(),"Waiting for a worker",str(input_path) if input_path else None))
    return jid
def enqueue_job(app, jid, handler):
    """Submit with a bounded in-process queue; reject overload instead of growing memory use."""
    if not JOB_SLOTS.acquire(blocking=False):
        update_job(Path(app.config["DB_PATH"]), jid, status="failed",
                   finished_at=now(), message="Worker queue is full; retry later",
                   log_text="Job was not started because the in-process queue reached its limit.")
        return False

    def guarded():
        try:
            run_job(app, jid, handler)
        finally:
            JOB_SLOTS.release()

    try:
        EXECUTOR.submit(guarded)
    except Exception:
        JOB_SLOTS.release()
        raise
    return True


def host_is_allowlisted(host, allowed_hosts):
    """Require an exact, explicitly configured hostname; no implicit wildcard domains."""
    normalized = (host or "").rstrip(".").lower()
    return bool(normalized) and normalized in {
        item.rstrip(".").lower() for item in allowed_hosts if item.strip()
    }


def run_job(app,jid,handler):
    db=Path(app.config["DB_PATH"]); start=time.monotonic()
    update_job(db,jid,status="running",started_at=now(),message="Processing",log_text="Job started")
    try:
        result=handler(); elapsed=int((time.monotonic()-start)*1000)
        update_job(db,jid,status="completed",finished_at=now(),duration_ms=elapsed,message="Completed successfully",log_text="Job completed in "+str(elapsed)+" ms",result_json=json.dumps(result["summary"],indent=2),output_path=str(result.get("output_path") or ""),rejected_path=str(result.get("rejected_path") or ""),summary_path=str(result.get("summary_path") or ""))
    except Exception as exc:
        elapsed=int((time.monotonic()-start)*1000)
        msg=(type(exc).__name__+": "+str(exc).replace("\n"," ")[:900])
        update_job(db,jid,status="failed",finished_at=now(),duration_ms=elapsed,message="Job failed — inspect execution log",log_text=msg)

def create_app(test_config=None):
    app=Flask(__name__)
    app.config.update(SECRET_KEY=os.environ.get("APP_SECRET_KEY") or secrets.token_hex(32),MAX_CONTENT_LENGTH=10*1024*1024,DB_PATH=str(DATA_DIR/"studio.sqlite3"),JOBS_DIR=str(DATA_DIR/"jobs"),AUTH_USERNAME=os.environ.get("APP_USERNAME",""),AUTH_PASSWORD=os.environ.get("APP_PASSWORD",""),SCRAPER_ALLOWED_HOSTS={h.strip().lower() for h in os.environ.get("BTL_SCRAPER_ALLOWED_HOSTS","").split(",") if h.strip()},TESTING=False)
    if test_config: app.config.update(test_config)
    init_db(Path(app.config["DB_PATH"])); Path(app.config["JOBS_DIR"]).mkdir(parents=True,exist_ok=True)
    def protected(fn):
        @wraps(fn)
        def wrapper(*args,**kwargs):
            u,p=app.config["AUTH_USERNAME"],app.config["AUTH_PASSWORD"]
            if not u or not p: return "Application authentication is not configured.",503
            auth=request.authorization
            if not auth or not hmac.compare_digest(auth.username or "",u) or not hmac.compare_digest(auth.password or "",p):
                return ("Authentication required",401,{"WWW-Authenticate":'Basic realm="BTL Automation Studio"'})
            return fn(*args,**kwargs)
        return wrapper
    def valid_csrf():
        return bool(session.get("csrf")) and hmac.compare_digest(str(request.form.get("csrf_token","")),session["csrf"])
    @app.get("/healthz")
    def healthz(): return jsonify({"status":"ok","service":"btl-automation-studio"})
    @app.get("/")
    @protected
    def dashboard():
        if "csrf" not in session: session["csrf"]=secrets.token_urlsafe(24)
        with connect(app.config["DB_PATH"]) as db: jobs=[dict(r) for r in db.execute("SELECT * FROM jobs ORDER BY created_at DESC LIMIT 20")]
        return render_template_string(PAGE,jobs=jobs,stats=stats(Path(app.config["DB_PATH"])),csrf=session["csrf"])
    @app.post("/jobs/cleaner")
    @protected
    def submit_cleaner():
        if not valid_csrf(): abort(400,"Invalid form token")
        upload=request.files.get("file")
        if not upload or not upload.filename: abort(400,"Select a source file")
        filename=secure_filename(upload.filename)
        if Path(filename).suffix.lower() not in {".csv",".xlsx",".xls"}: abort(400,"Supported formats are CSV, XLSX and XLS")
        jid=new_job(Path(app.config["DB_PATH"]),"cleaner"); folder=Path(app.config["JOBS_DIR"])/jid; folder.mkdir()
        source=folder/filename; upload.save(source); update_job(Path(app.config["DB_PATH"]),jid,input_path=str(source))
        validate= request.form.get("validate_email")=="on"; dedupe=request.form.get("deduplicate")=="on"; email=request.form.get("email_column","").strip() or None
        def handler():
            frame=cleaner.read_input(source); clean,rejected,counts=cleaner.clean_dataframe(frame,validate,email,dedupe)
            ext=".xlsx" if source.suffix.lower() in {".xlsx",".xls"} else ".csv"; out=folder/("cleaned"+ext); cleaner.write_output(clean,out)
            reject=None
            if validate: reject=folder/("rejected"+ext); cleaner.write_output(rejected,reject)
            summary={"module":"cleaner","source_file":filename,**counts}; summary_file=folder/"summary.json"; summary_file.write_text(json.dumps(summary,indent=2),encoding="utf-8")
            return {"summary":summary,"output_path":out,"rejected_path":reject,"summary_path":summary_file}
        if not enqueue_job(app,jid,handler):
            flash("Worker queue is full. Retry when an active job finishes.")
            return redirect(url_for("dashboard")), 503
        flash("Cleaner job "+jid[:8]+" queued."); return redirect(url_for("dashboard"))
    @app.post("/jobs/scraper")
    @protected
    def submit_scraper():
        if not valid_csrf(): abort(400,"Invalid form token")
        url=request.form.get("url","").strip(); parsed=urlparse(url)
        if parsed.scheme not in {"http","https"} or not parsed.hostname: abort(400,"Enter a complete HTTP or HTTPS URL")
        if not host_is_allowlisted(parsed.hostname, app.config["SCRAPER_ALLOWED_HOSTS"]):
            abort(403, "This hostname is not on the operator's scraper allowlist. Configure BTL_SCRAPER_ALLOWED_HOSTS with exact approved hostnames.")
        try:
            fields=scraper.parse_fields([x.strip() for x in request.form.get("fields","").splitlines() if x.strip()])
            pages=int(request.form.get("max_pages","1"))
            if not 1<=pages<=100: raise ValueError("Maximum pages must be between 1 and 100")
        except (ValueError,TypeError) as exc: abort(400,str(exc))
        item=request.form.get("item_selector","").strip() or None; nxt=request.form.get("next_selector","").strip() or None
        jid=new_job(Path(app.config["DB_PATH"]),"scraper"); folder=Path(app.config["JOBS_DIR"])/jid; folder.mkdir()
        def handler():
            rows,counts=scraper.scrape(url,fields,nxt,max_pages=pages,item_selector=item)
            out=folder/"scraped_data.csv"; scraper.save_results(rows,out)
            summary={"module":"scraper","source_host":parsed.hostname,**counts}; summary_file=folder/"summary.json"; summary_file.write_text(json.dumps(summary,indent=2),encoding="utf-8")
            return {"summary":summary,"output_path":out,"summary_path":summary_file}
        if not enqueue_job(app,jid,handler):
            flash("Worker queue is full. Retry when an active job finishes.")
            return redirect(url_for("dashboard")), 503
        flash("Scraper job "+jid[:8]+" queued."); return redirect(url_for("dashboard"))
    @app.get("/api/jobs")
    @protected
    def api_jobs():
        with connect(app.config["DB_PATH"]) as db: jobs=[dict(r) for r in db.execute("SELECT id,module,status,created_at,message,duration_ms FROM jobs ORDER BY created_at DESC LIMIT 20")]
        return jsonify({"stats":stats(Path(app.config["DB_PATH"])),"jobs":jobs})
    @app.get("/jobs/<jid>")
    @protected
    def job_detail(jid):
        job=get_job(Path(app.config["DB_PATH"]),jid)
        if not job: abort(404)
        return render_template_string(DETAIL,job=job)
    @app.get("/jobs/<jid>/download/<kind>")
    @protected
    def download_job(jid,kind):
        job=get_job(Path(app.config["DB_PATH"]),jid)
        if not job or job["status"]!="completed": abort(404)
        field={"output":"output_path","rejected":"rejected_path","summary":"summary_path"}.get(kind)
        if not field or not job.get(field): abort(404)
        target=Path(job[field]).resolve(); root=(Path(app.config["JOBS_DIR"])/jid).resolve()
        if root not in target.parents or not target.is_file(): abort(404)
        return send_file(target,as_attachment=True,download_name=target.name)
    return app

app=create_app()
