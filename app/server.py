"""Small, self-hosted research observatory API. No external Python packages required."""
from __future__ import annotations

import json
import os
import re
import sqlite3
import threading
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("SAGE_RADAR_DB", ROOT.parent / "data" / "observatory.sqlite3"))
ARXIV = "http://export.arxiv.org/api/query"
CROSSREF = "https://api.crossref.org/works"
ATOM = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
DEFAULT_SETTINGS = {"daily_time": "08:30", "daily_enabled": True, "timezone": "Asia/Shanghai", "language": "zh", "weights": {"vision": 25, "project": 25, "method": 20, "novelty": 15, "reproducibility": 10, "venue": 5}}
DIRECTIONS = [
    {"id": "explainable", "number": "01", "title": "可解释人工智能", "en": "Explainable AI", "question": "AI 如何形成空间认知能力，其内部计算机制能否被理解和调控？", "tags": ["Mechanistic interpretability", "Representation geometry", "Sparse autoencoders", "Causal intervention"]},
    {"id": "lightweight", "number": "02", "title": "轻量化具身智能", "en": "Lightweight Embodied Intelligence", "question": "如何以更少的参数、数据和算力构建优秀的空间认知与行动能力？", "tags": ["Small VLMs", "Mechanism distillation", "Efficient agents", "Spatial memory"]},
    {"id": "geospatial", "number": "03", "title": "地理空间感知具身智能", "en": "Geospatially Aware Embodied Intelligence", "question": "如何让智能体在复杂地理环境中自主感知、推理、规划和行动？", "tags": ["Geospatial models", "Cognitive maps", "Outdoor navigation", "Remote sensing"]},
]
PHASES = [
    {"title":"理解空间智能", "en":"Understanding Spatial Intelligence", "period":"2027", "items":["空间表征几何", "空间流形与等变性", "空间专属计算回路", "空间智能形成条件", "训练过程中的能力演化"]},
    {"title":"调控空间智能", "en":"Controlling Spatial Intelligence", "period":"2027 — 2028", "items":["空间特征解耦", "空间能力编辑", "因果干预", "几何一致性约束", "空间机制迁移"]},
    {"title":"构建高效空间智能", "en":"Engineering Efficient Spatial Intelligence", "period":"2028 — 2029", "items":["空间机制蒸馏", "空间模型压缩", "原生空间敏感架构", "小型空间基础模型", "端侧部署"]},
    {"title":"具身空间智能", "en":"Embodied Spatial Intelligence", "period":"2029 — 2030", "items":["空间记忆", "认知地图", "主动感知", "轻量化具身智能体", "闭环环境交互"]},
    {"title":"地理空间具身智能", "en":"Geospatially Aware Embodied Intelligence", "period":"2030+", "items":["多尺度地理认知", "地图与实时观测融合", "地理空间世界模型", "城市自主探索", "灾害调查智能体"]},
]
HYPOTHESES = [
    ("H1", "空间涌现假设", "Spatial Emergence Hypothesis", "空间智能可能是模型学习与环境交互过程中形成的涌现能力。"),
    ("H2", "结构化表征假设", "Structured Representation Hypothesis", "空间信息可能形成具有几何结构的内部表征。"),
    ("H3", "空间回路假设", "Spatial Circuit Hypothesis", "部分空间认知能力可能依赖具有功能选择性的计算回路。"),
    ("H4", "空间组合性假设", "Spatial Compositionality Hypothesis", "复杂空间认知可能由基础空间计算机制组合形成。"),
    ("H5", "空间可编辑性假设", "Spatial Editability Hypothesis", "部分空间能力可能通过内部机制干预实现定向调控。"),
    ("H6", "空间可压缩性假设", "Spatial Compressibility Hypothesis", "空间计算机制可能在更小的模型中被保留或重建。"),
    ("H7", "具身涌现假设", "Embodied Emergence Hypothesis", "环境交互可能促进空间认知能力的形成与泛化。"),
    ("H8", "地理先验假设", "Geospatial Prior Hypothesis", "地理知识可能提升智能体在复杂地理环境中的行动效率与适应性。"),
]
VENUES = [
    {"id":"ieee-tpami","name":"IEEE TPAMI","full_name":"IEEE Transactions on Pattern Analysis and Machine Intelligence","group":"IEEE","kind":"journal","issn":"0162-8828","coverage":"正式期刊论文 · Crossref DOI 元数据"},
    {"id":"ieee-tgrs","name":"IEEE TGRS","full_name":"IEEE Transactions on Geoscience and Remote Sensing","group":"IEEE","kind":"journal","issn":"0196-2892","coverage":"正式期刊论文 · Crossref DOI 元数据"},
    {"id":"ieee-tits","name":"IEEE T-ITS","full_name":"IEEE Transactions on Intelligent Transportation Systems","group":"IEEE","kind":"journal","issn":"1524-9050","coverage":"正式期刊论文 · Crossref DOI 元数据"},
    {"id":"neurips","name":"NeurIPS","full_name":"Conference on Neural Information Processing Systems","group":"计算机 A 类会议","kind":"conference","query":"Neural Information Processing Systems","coverage":"会议论文元数据 · Crossref 检索"},
    {"id":"icml","name":"ICML","full_name":"International Conference on Machine Learning","group":"计算机 A 类会议","kind":"conference","query":"International Conference on Machine Learning","coverage":"会议论文元数据 · Crossref 检索"},
    {"id":"iclr","name":"ICLR","full_name":"International Conference on Learning Representations","group":"计算机 A 类会议","kind":"conference","query":"International Conference on Learning Representations","coverage":"会议论文元数据 · Crossref 检索"},
    {"id":"cvpr","name":"CVPR","full_name":"IEEE/CVF Conference on Computer Vision and Pattern Recognition","group":"计算机 A 类会议","kind":"conference","query":"Computer Vision and Pattern Recognition","coverage":"会议论文元数据 · Crossref 检索"},
    {"id":"iccv","name":"ICCV","full_name":"IEEE/CVF International Conference on Computer Vision","group":"计算机 A 类会议","kind":"conference","query":"International Conference on Computer Vision","coverage":"会议论文元数据 · Crossref 检索"},
    {"id":"eccv","name":"ECCV","full_name":"European Conference on Computer Vision","group":"计算机 A 类会议","kind":"conference","query":"European Conference on Computer Vision","coverage":"会议论文元数据 · Crossref 检索"},
    {"id":"acl","name":"ACL","full_name":"Annual Meeting of the Association for Computational Linguistics","group":"计算机 A 类会议","kind":"conference","query":"Annual Meeting of the Association for Computational Linguistics","coverage":"会议论文元数据 · Crossref 检索"},
    {"id":"aaai","name":"AAAI","full_name":"AAAI Conference on Artificial Intelligence","group":"计算机 A 类会议","kind":"conference","query":"AAAI Conference on Artificial Intelligence","coverage":"会议论文元数据 · Crossref 检索"},
    {"id":"ijcai","name":"IJCAI","full_name":"International Joint Conference on Artificial Intelligence","group":"计算机 A 类会议","kind":"conference","query":"International Joint Conference on Artificial Intelligence","coverage":"会议论文元数据 · Crossref 检索"},
    {"id":"corl","name":"CoRL","full_name":"Conference on Robot Learning","group":"计算机 A 类会议","kind":"conference","query":"Conference on Robot Learning","coverage":"会议论文元数据 · Crossref 检索"},
    {"id":"rss","name":"RSS","full_name":"Robotics: Science and Systems","group":"计算机 A 类会议","kind":"conference","query":"Robotics Science and Systems","coverage":"会议论文元数据 · Crossref 检索"},
    {"id":"icra","name":"ICRA","full_name":"IEEE International Conference on Robotics and Automation","group":"计算机 A 类会议","kind":"conference","query":"International Conference on Robotics and Automation","coverage":"会议论文元数据 · Crossref 检索"},
    {"id":"iros","name":"IROS","full_name":"IEEE/RSJ International Conference on Intelligent Robots and Systems","group":"计算机 A 类会议","kind":"conference","query":"International Conference on Intelligent Robots and Systems","coverage":"会议论文元数据 · Crossref 检索"},
    {"id":"nature","name":"Nature","full_name":"Nature","group":"Nature 及子刊","kind":"journal","issn":"0028-0836","coverage":"正式期刊论文 · Crossref DOI 元数据"},
    {"id":"nature-mi","name":"Nature Machine Intelligence","full_name":"Nature Machine Intelligence","group":"Nature 及子刊","kind":"journal","issn":"2522-5839","coverage":"正式期刊论文 · Crossref DOI 元数据"},
    {"id":"nature-cs","name":"Nature Computational Science","full_name":"Nature Computational Science","group":"Nature 及子刊","kind":"journal","issn":"2662-4443","coverage":"正式期刊论文 · Crossref DOI 元数据"},
    {"id":"nature-communications","name":"Nature Communications","full_name":"Nature Communications","group":"Nature 及子刊","kind":"journal","issn":"2041-1723","coverage":"正式期刊论文 · Crossref DOI 元数据"},
    {"id":"nature-human-behaviour","name":"Nature Human Behaviour","full_name":"Nature Human Behaviour","group":"Nature 及子刊","kind":"journal","issn":"2397-334X","coverage":"正式期刊论文 · Crossref DOI 元数据"},
    {"id":"nature-geoscience","name":"Nature Geoscience","full_name":"Nature Geoscience","group":"Nature 及子刊","kind":"journal","issn":"1752-0894","coverage":"正式期刊论文 · Crossref DOI 元数据"},
    {"id":"science","name":"Science","full_name":"Science","group":"Science","kind":"journal","issn":"0036-8075","coverage":"正式期刊论文 · Crossref DOI 元数据"},
    {"id":"science-robotics","name":"Science Robotics","full_name":"Science Robotics","group":"Science","kind":"journal","issn":"2470-9476","coverage":"正式期刊论文 · Crossref DOI 元数据"},
    {"id":"science-advances","name":"Science Advances","full_name":"Science Advances","group":"Science","kind":"journal","issn":"2375-2548","coverage":"正式期刊论文 · Crossref DOI 元数据"},
    {"id":"pnas","name":"PNAS","full_name":"Proceedings of the National Academy of Sciences","group":"PNAS","kind":"journal","issn":"0027-8424","coverage":"正式期刊论文 · Crossref DOI 元数据"},
]
_VENUE_CACHE = {}

def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH, timeout=20)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    return db

def init_db():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS papers(id TEXT PRIMARY KEY, title TEXT NOT NULL, authors TEXT NOT NULL, abstract TEXT NOT NULL, published TEXT, updated TEXT, primary_category TEXT, categories TEXT, doi TEXT, pdf_url TEXT, abs_url TEXT, score INTEGER, favorite INTEGER DEFAULT 0, read_status TEXT DEFAULT 'unread', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS kv(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS job_logs(id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, status TEXT, message TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS notes(paper_id TEXT PRIMARY KEY, note TEXT NOT NULL, updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
        """)
        if not db.execute("SELECT 1 FROM kv WHERE key='settings'").fetchone():
            db.execute("INSERT INTO kv(key,value) VALUES('settings',?)", (json.dumps(DEFAULT_SETTINGS),))
        if not db.execute("SELECT 1 FROM kv WHERE key='hypotheses'").fetchone():
            db.execute("INSERT INTO kv(key,value) VALUES('hypotheses',?)", (json.dumps([{"id":i,"title":t,"en":e,"description":d,"status":"待检验","evidence":0,"falsifiable":"记录可复现的支持与反例证据，再更新证据强度。"} for i,t,e,d in HYPOTHESES], ensure_ascii=False),))
        if not db.execute("SELECT 1 FROM kv WHERE key='roadmap'").fetchone():
            db.execute("INSERT INTO kv(key,value) VALUES('roadmap',?)", (json.dumps(PHASES, ensure_ascii=False),))

def terms_for_query():
    return '("spatial intelligence" OR "spatial reasoning" OR "spatial representation" OR "embodied intelligence" OR "mechanistic interpretability" OR "world model" OR "geospatial")'

def relevance(title, abstract, weights=None):
    text = (title + " " + abstract).lower()
    dimensions = {
        "vision": ("spatial intelligence", "spatial reasoning", "spatial cognition", "spatial representation", "spatial understanding", "geospatial", "geographic"),
        "project": ("spatial", "embodied", "world model", "navigation", "robot", "remote sensing"),
        "method": ("mechanistic interpretability", "circuit", "activation patching", "causal intervention", "sparse autoencoder", "representation geometry"),
        "novelty": ("spatial", "emergence", "world model", "active perception", "cognitive map"),
        "reproducibility": ("github", "code is available", "open-source", "open source", "dataset"),
        "venue": ("neurips", "icml", "iclr", "cvpr", "iccv", "corl", "rss", "icra"),
    }
    weights = weights or DEFAULT_SETTINGS["weights"]
    total = sum(max(0, int(weights.get(key, 0))) for key in dimensions) or 100
    matched = sum(max(0, int(weights.get(key, 0))) for key, terms in dimensions.items() if any(term in text for term in terms))
    return min(96, 30 + round(66 * matched / total))

def sync_arxiv(max_results=60):
    params = urllib.parse.urlencode({"search_query": "all:" + terms_for_query(), "start": 0, "max_results": min(max_results, 100), "sortBy": "submittedDate", "sortOrder": "descending"})
    req = urllib.request.Request(f"{ARXIV}?{params}", headers={"User-Agent": "SageRadar/1.0 (personal research observatory)"})
    with urllib.request.urlopen(req, timeout=35) as response:
        root = ET.fromstring(response.read())
    with connect() as db: weights=(get_kv(db,"settings") or DEFAULT_SETTINGS).get("weights")
    rows=[]
    for entry in root.findall("a:entry", ATOM):
        raw_id=(entry.findtext("a:id", default="", namespaces=ATOM)).strip()
        paper_id=raw_id.rsplit("/",1)[-1]
        if not paper_id: continue
        title=re.sub(r"\s+", " ", entry.findtext("a:title", default="", namespaces=ATOM)).strip()
        abstract=re.sub(r"\s+", " ", entry.findtext("a:summary", default="", namespaces=ATOM)).strip()
        authors=[a.findtext("a:name",default="",namespaces=ATOM) for a in entry.findall("a:author",ATOM)]
        cats=[c.attrib.get("term","") for c in entry.findall("a:category",ATOM)]
        doi=entry.findtext("arxiv:doi", default="", namespaces=ATOM)
        rows.append((paper_id,title,json.dumps(authors,ensure_ascii=False),abstract,entry.findtext("a:published",default="",namespaces=ATOM),entry.findtext("a:updated",default="",namespaces=ATOM),cats[0] if cats else "",json.dumps(cats),doi or None,f"https://arxiv.org/pdf/{paper_id}",f"https://arxiv.org/abs/{paper_id}",relevance(title,abstract,weights)))
    with connect() as db:
        db.executemany("""INSERT INTO papers(id,title,authors,abstract,published,updated,primary_category,categories,doi,pdf_url,abs_url,score) VALUES(?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET title=excluded.title,authors=excluded.authors,abstract=excluded.abstract,updated=excluded.updated,primary_category=excluded.primary_category,categories=excluded.categories,doi=excluded.doi,score=excluded.score""", rows)
        db.execute("INSERT INTO job_logs(kind,status,message) VALUES('arxiv_sync','success',?)", (f"Fetched {len(rows)} records from arXiv Atom API",))
    return len(rows)

def venue_by_id(venue_id):
    return next((venue for venue in VENUES if venue["id"] == venue_id), None)

def strip_markup(value):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", value or "")).strip()

def crossref_date(item):
    for key in ("published-print", "published-online", "published", "issued", "created"):
        parts=(item.get(key) or {}).get("date-parts") or []
        if parts and parts[0]:
            vals=parts[0]
            return "-".join(str(v).zfill(2) if i else str(v) for i,v in enumerate(vals))
    return ""

def crossref_paper(item, venue):
    title=(item.get("title") or ["Untitled"])[0].strip()
    abstract=strip_markup(item.get("abstract", ""))
    authors=[]
    for author in item.get("author") or []:
        name=" ".join(x for x in (author.get("given", ""), author.get("family", "")) if x).strip()
        if name: authors.append(name)
    doi=item.get("DOI", "")
    url=item.get("URL") or (f"https://doi.org/{doi}" if doi else "")
    links=item.get("link") or []
    pdf=next((link.get("URL") for link in links if "pdf" in (link.get("content-type") or "").lower()), "")
    text=f"{title} {abstract} {venue['name']}"
    score=relevance(text, "", DEFAULT_SETTINGS["weights"])
    return {"id":doi or url or title,"title":title,"authors":authors,"abstract":abstract,"published":crossref_date(item),"doi":doi,"url":url,"pdf_url":pdf,"venue":venue["name"],"venue_group":venue["group"],"type":item.get("type", ""),"score":score,"analysis_type":"Crossref metadata"}

def fetch_venue_papers(venue_id, limit=20, year_from=None):
    venue=venue_by_id(venue_id)
    if not venue: raise ValueError("Unknown venue")
    params={"rows":min(max(int(limit),1),50),"sort":"published","order":"desc","select":"DOI,title,author,abstract,published-print,published-online,published,issued,created,URL,link,type,container-title"}
    endpoint=CROSSREF
    if venue.get("issn"):
        endpoint=f"{CROSSREF}/journals/{venue['issn']}/works"
    else:
        params["query.container-title"]=venue.get("query",venue["full_name"])
    if year_from:
        params["filter"]=(params.get("filter","")+"," if params.get("filter") else "")+f"from-pub-date:{year_from}-01-01"
    query=urllib.parse.urlencode(params)
    cache_key=f"{venue_id}:{query}"
    cached=_VENUE_CACHE.get(cache_key)
    if cached and time.time()-cached[0] < 600:
        return cached[1]
    mailto=os.getenv("SAGE_RADAR_MAILTO", "")
    agent="SageRadar/1.1 (personal research observatory)" + (f" mailto:{mailto}" if mailto else "")
    req=urllib.request.Request(f"{CROSSREF}?{query}",headers={"User-Agent":agent,"Accept":"application/json"})
    with urllib.request.urlopen(req,timeout=35) as response:
        payload=json.loads(response.read())
    items=payload.get("message",{}).get("items",[])
    papers=[crossref_paper(item,venue) for item in items]
    result={"venue":venue,"papers":papers,"source":"Crossref REST API","query":query,"coverage_note":"Crossref metadata coverage varies by publisher. Abstracts may be absent; DOI and publisher links are retained when supplied.","analysis":{"label":"Metadata and abstract based","method":"Local keyword relevance score against the spatial intelligence research vision","limitations":["score is a personal reading priority, not paper quality or acceptance status","no full-text claim is made when Crossref has no abstract","conference indexing depends on Crossref container metadata"]}}
    _VENUE_CACHE[cache_key]=(time.time(),result)
    return result

def decode_paper(row):
    p=dict(row); p["authors"]=json.loads(p["authors"]); p["categories"]=json.loads(p["categories"]); p["favorite"]=bool(p["favorite"]); return p

def get_kv(db,key):
    row=db.execute("SELECT value FROM kv WHERE key=?",(key,)).fetchone()
    return json.loads(row[0]) if row else None

def dashboard():
    with connect() as db:
        total=db.execute("SELECT COUNT(*) FROM papers").fetchone()[0]
        today=datetime.now(timezone.utc).date().isoformat()
        recent=db.execute("SELECT * FROM papers ORDER BY published DESC LIMIT 5").fetchall()
        saved=db.execute("SELECT COUNT(*) FROM papers WHERE favorite=1").fetchone()[0]
        unread=db.execute("SELECT COUNT(*) FROM papers WHERE read_status='unread'").fetchone()[0]
        jobs=db.execute("SELECT * FROM job_logs ORDER BY id DESC LIMIT 4").fetchall()
        return {"papers_total":total,"papers_today":db.execute("SELECT COUNT(*) FROM papers WHERE substr(published,1,10)=?",(today,)).fetchone()[0],"favorites":saved,"unread":unread,"top_papers":[decode_paper(x) for x in recent],"directions":DIRECTIONS,"roadmap":get_kv(db,"roadmap"),"hypotheses":get_kv(db,"hypotheses"),"recent_jobs":[dict(j) for j in jobs],"last_sync": jobs[0]["created_at"] if jobs else None}

class Handler(BaseHTTPRequestHandler):
    server_version="SageRadar/1.0"
    def log_message(self, fmt,*args): print(f"[{self.log_date_time_string()}] {fmt % args}")
    def send_json(self, data, status=200):
        raw=json.dumps(data,ensure_ascii=False).encode(); self.send_response(status); self.send_header("Content-Type","application/json; charset=utf-8"); self.send_header("Content-Length",str(len(raw))); self.send_header("Cache-Control","no-store"); self.end_headers(); self.wfile.write(raw)
    def body(self):
        n=int(self.headers.get("Content-Length","0")); return json.loads(self.rfile.read(n) or b"{}")
    def do_HEAD(self):
        path=urllib.parse.urlsplit(self.path).path
        if path=="/" or path=="/index.html":
            self.send_response(200); self.send_header("Content-Type","text/html; charset=utf-8"); self.end_headers(); return
        if path.startswith("/static/"):
            file=(ROOT/path.lstrip("/")).resolve()
            if str(file).startswith(str((ROOT/"static").resolve())) and file.is_file():
                self.send_response(200); self.send_header("Content-Type","text/css; charset=utf-8" if file.suffix==".css" else "application/javascript; charset=utf-8"); self.end_headers(); return
        self.send_error(404)
    def do_GET(self):
        path=urllib.parse.urlsplit(self.path).path
        if path=="/api/dashboard": return self.send_json(dashboard())
        if path=="/api/papers":
            q=urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query); search=q.get("q",[""])[0].strip(); status=q.get("status",[""])[0]; only_fav=q.get("favorite",[""])[0]
            sql="SELECT * FROM papers WHERE 1=1"; args=[]
            if search: sql+=" AND (title LIKE ? OR abstract LIKE ? OR authors LIKE ?)"; args += [f"%{search}%"]*3
            if status=="unread": sql+=" AND read_status='unread'"
            if status=="read": sql+=" AND read_status='read'"
            if only_fav=="1": sql+=" AND favorite=1"
            sql+=" ORDER BY published DESC LIMIT 250"
            with connect() as db: papers=[decode_paper(r) for r in db.execute(sql,args).fetchall()]
            return self.send_json({"papers":papers,"total":len(papers),"source":"arXiv API","score_method":"Local keyword heuristic; reading priority only"})
        if path=="/api/venues":
            return self.send_json({"venues":VENUES,"groups":["IEEE","计算机 A 类会议","Nature 及子刊","Science","PNAS"],"source":"Curated venue registry; paper metadata fetched from Crossref when requested"})
        if path=="/api/venue-papers":
            query=urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            venue_id=query.get("venue",[""])[0]
            try:
                return self.send_json(fetch_venue_papers(venue_id, query.get("limit",[20])[0], query.get("year_from",[""])[0] or None))
            except ValueError as exc:
                return self.send_json({"error":str(exc)},400)
            except Exception as exc:
                return self.send_json({"error":f"Crossref request failed: {exc}"},502)
        if path=="/api/settings":
            with connect() as db: return self.send_json(get_kv(db,"settings"))
        if path=="/api/roadmap":
            with connect() as db: return self.send_json(get_kv(db,"roadmap"))
        if path=="/api/hypotheses":
            with connect() as db: return self.send_json(get_kv(db,"hypotheses"))
        if path=="/api/brief":
            with connect() as db: papers=[decode_paper(x) for x in db.execute("SELECT * FROM papers ORDER BY published DESC LIMIT 8").fetchall()]
            return self.send_json({"date":datetime.now().date().isoformat(),"source":"arXiv API","analysis_type":"Metadata and abstract summary; AI analysis is not configured","papers":papers,"message":"日报基于已抓取的论文元数据与摘要。配置 AI 服务前不生成实验结论或论文深度分析。"})
        if path=="/api/jobs":
            with connect() as db: return self.send_json([dict(x) for x in db.execute("SELECT * FROM job_logs ORDER BY id DESC LIMIT 30")])
        if path=="/api/export":
            with connect() as db: rows=[decode_paper(r) for r in db.execute("SELECT * FROM papers ORDER BY published DESC").fetchall()]
            raw=json.dumps(rows,ensure_ascii=False,indent=2).encode(); self.send_response(200); self.send_header("Content-Type","application/json; charset=utf-8"); self.send_header("Content-Disposition","attachment; filename=sage-radar-papers.json"); self.send_header("Content-Length",str(len(raw))); self.end_headers(); return self.wfile.write(raw)
        if path=="/" or path=="/index.html":
            raw=(ROOT/"static"/"index.html").read_bytes(); self.send_response(200); self.send_header("Content-Type","text/html; charset=utf-8"); self.send_header("Content-Length",str(len(raw))); self.end_headers(); return self.wfile.write(raw)
        if path.startswith("/static/"):
            file=(ROOT/path.lstrip("/")).resolve()
            if not str(file).startswith(str((ROOT/"static").resolve())): return self.send_json({"error":"Not found"},404)
            try: raw=file.read_bytes()
            except OSError: return self.send_json({"error":"Not found"},404)
            self.send_response(200); self.send_header("Content-Type","text/css; charset=utf-8" if file.suffix==".css" else "application/javascript; charset=utf-8"); self.send_header("Content-Length",str(len(raw))); self.end_headers(); return self.wfile.write(raw)
        return self.send_json({"error":"Not found"},404)
    def do_POST(self):
        path=urllib.parse.urlsplit(self.path).path
        if path=="/api/sync":
            try: count=sync_arxiv(); return self.send_json({"ok":True,"count":count,"source":"arXiv API"})
            except Exception as e:
                with connect() as db: db.execute("INSERT INTO job_logs(kind,status,message) VALUES('arxiv_sync','error',?)",(str(e)[:500],))
                return self.send_json({"ok":False,"error":str(e)},502)
        if path=="/api/export":
            with connect() as db: rows=[decode_paper(r) for r in db.execute("SELECT * FROM papers ORDER BY published DESC").fetchall()]
            self.send_response(200); self.send_header("Content-Type","application/json; charset=utf-8"); self.send_header("Content-Disposition","attachment; filename=sage-radar-papers.json"); raw=json.dumps(rows,ensure_ascii=False,indent=2).encode(); self.send_header("Content-Length",str(len(raw))); self.end_headers(); return self.wfile.write(raw)
        return self.send_json({"error":"Not found"},404)
    def do_PUT(self):
        path=urllib.parse.urlsplit(self.path).path; payload=self.body()
        if path in ("/api/settings","/api/roadmap","/api/hypotheses"):
            key=path.rsplit("/",1)[-1]
            with connect() as db: db.execute("INSERT INTO kv(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(key,json.dumps(payload,ensure_ascii=False)))
            return self.send_json({"ok":True})
        return self.send_json({"error":"Not found"},404)
    def do_PATCH(self):
        match=re.fullmatch(r"/api/papers/([^/]+)",urllib.parse.urlsplit(self.path).path)
        if not match: return self.send_json({"error":"Not found"},404)
        pid=urllib.parse.unquote(match.group(1)); payload=self.body()
        with connect() as db:
            fields=[]; args=[]
            if "favorite" in payload: fields.append("favorite=?"); args.append(int(bool(payload["favorite"])))
            if "read_status" in payload and payload["read_status"] in ("read","unread"): fields.append("read_status=?"); args.append(payload["read_status"])
            if "note" in payload:
                db.execute("INSERT INTO notes(paper_id,note,updated_at) VALUES(?,?,CURRENT_TIMESTAMP) ON CONFLICT(paper_id) DO UPDATE SET note=excluded.note,updated_at=CURRENT_TIMESTAMP",(pid,payload["note"]))
            if fields: db.execute("UPDATE papers SET "+",".join(fields)+" WHERE id=?",args+[pid])
            row=db.execute("SELECT * FROM papers WHERE id=?",(pid,)).fetchone()
            if not row:return self.send_json({"error":"Paper not found"},404)
            result=decode_paper(row); note=db.execute("SELECT note FROM notes WHERE paper_id=?",(pid,)).fetchone(); result["note"]=note[0] if note else ""
            db.commit()
            return self.send_json(result)

def scheduler():
    last_run=None
    while True:
        try:
            with connect() as db: settings=get_kv(db,"settings") or DEFAULT_SETTINGS
            now=datetime.now(ZoneInfo(settings.get("timezone") or os.getenv("TZ","Asia/Shanghai"))); key=now.strftime("%Y-%m-%d")
            if settings.get("daily_enabled") and now.strftime("%H:%M")==settings.get("daily_time","08:30") and last_run!=key:
                try: sync_arxiv(); last_run=key
                except Exception as exc:
                    with connect() as db: db.execute("INSERT INTO job_logs(kind,status,message) VALUES('scheduled_sync','error',?)",(str(exc)[:500],))
            time.sleep(30)
        except Exception: time.sleep(30)

if __name__=="__main__":
    init_db(); threading.Thread(target=scheduler,daemon=True).start()
    host=os.getenv("HOST","0.0.0.0"); port=int(os.getenv("PORT","8000"))
    print(f"Sage Radar listening at http://{host}:{port} · SQLite: {DB_PATH}")
    ThreadingHTTPServer((host,port),Handler).serve_forever()
