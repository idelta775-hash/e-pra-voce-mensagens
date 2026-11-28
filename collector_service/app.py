import os,re,uuid
from flask import Flask,request,jsonify
import psycopg
from psycopg.rows import dict_row

ALLOWED_ORIGIN=os.environ.get("ALLOWED_ORIGIN","").rstrip("/")
ADMIN_TOKEN=os.environ.get("ADMIN_TOKEN","")
DATABASE_URL=os.environ.get("DATABASE_URL","")
CONTENT={"card_editor"}
LOCALES={"pt-BR","en-US","es-MX"}
EVENTS={"editor_opt_in","landing_view","card_generated","calendar_generated"}
SOURCES={"direct","youtube","pinterest","facebook","instagram","tiktok","whatsapp","telegram","other"}
CAMPAIGN=re.compile(r"^[A-Za-z0-9_.-]{0,80}$")
MEDIUM=re.compile(r"^[A-Za-z0-9_.-]{0,40}$")
app=Flask(__name__)

def db():
 if not DATABASE_URL: raise RuntimeError("DATABASE_URL_REQUIRED")
 return psycopg.connect(DATABASE_URL,autocommit=True,row_factory=dict_row)

def ensure_schema():
 with db() as c:
  c.execute("""CREATE TABLE IF NOT EXISTS epv_events(
   id UUID PRIMARY KEY,
   received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
   day DATE NOT NULL DEFAULT CURRENT_DATE,
   content TEXT NOT NULL,
   locale TEXT NOT NULL,
   event TEXT NOT NULL,
   source TEXT NOT NULL,
   medium TEXT NOT NULL,
   campaign TEXT NOT NULL
  )""")
  c.execute("CREATE INDEX IF NOT EXISTS epv_events_day_idx ON epv_events(day)")
  c.execute("CREATE INDEX IF NOT EXISTS epv_events_rollup_idx ON epv_events(day,content,locale,event,source,campaign)")

def cors(resp):
 if ALLOWED_ORIGIN and request.headers.get("Origin")==ALLOWED_ORIGIN:
  resp.headers["Access-Control-Allow-Origin"]=ALLOWED_ORIGIN
  resp.headers["Vary"]="Origin"
  resp.headers["Access-Control-Allow-Headers"]="Content-Type"
  resp.headers["Access-Control-Allow-Methods"]="POST, OPTIONS"
 resp.headers["Cache-Control"]="no-store"
 return resp

@app.after_request
def after(resp): return cors(resp)

@app.get("/health")
def health():
 try:
  ensure_schema()
  with db() as c:c.execute("SELECT 1").fetchone()
  return jsonify(ok=True,storage="postgres",pii_stored=False)
 except Exception:
  return jsonify(ok=False),503

@app.route("/event",methods=["POST","OPTIONS"])
def event():
 if request.method=="OPTIONS":
  if request.headers.get("Origin")!=ALLOWED_ORIGIN:return jsonify(error="ORIGIN"),403
  return ("",204)
 if request.headers.get("Origin")!=ALLOWED_ORIGIN:return jsonify(error="ORIGIN"),403
 if request.content_type!="application/json":return jsonify(error="TYPE"),415
 raw=request.get_data(cache=True)
 if not 1<=len(raw)<=2048:return jsonify(error="SIZE"),400
 x=request.get_json(silent=True)
 required={"event_id","content","locale","event","source","medium","campaign","consent","audience"}
 if not isinstance(x,dict) or set(x)!=required:return jsonify(error="FIELDS"),400
 try:
  eid=str(uuid.UUID(str(x["event_id"])))
 except Exception:return jsonify(error="EVENT_ID"),400
 if eid!=str(x["event_id"]):return jsonify(error="EVENT_ID"),400
 if x["consent"] is not True or x["audience"]!="adult_general":return jsonify(error="CONSENT"),400
 if x["content"] not in CONTENT or x["locale"] not in LOCALES or x["event"] not in EVENTS or x["source"] not in SOURCES:return jsonify(error="ALLOWLIST"),400
 medium=str(x["medium"] or "")[:40];campaign=str(x["campaign"] or "")[:80]
 if not MEDIUM.fullmatch(medium) or not CAMPAIGN.fullmatch(campaign):return jsonify(error="ATTRIBUTION"),400
 ensure_schema()
 with db() as c:
  r=c.execute("""INSERT INTO epv_events(id,content,locale,event,source,medium,campaign)
  VALUES(%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(id) DO NOTHING RETURNING id""",
  (eid,x["content"],x["locale"],x["event"],x["source"],medium,campaign)).fetchone()
 return jsonify(inserted=bool(r)),201 if r else 200

@app.get("/report")
def report():
 auth=request.headers.get("Authorization","")
 if not ADMIN_TOKEN or auth!=f"Bearer {ADMIN_TOKEN}":return jsonify(error="UNAUTHORIZED"),401
 ensure_schema()
 with db() as c:
  rows=c.execute("""SELECT day::text,content,locale,event,source,medium,campaign,count(*)::int AS count
  FROM epv_events GROUP BY 1,2,3,4,5,6,7 ORDER BY 1 DESC,2,3,4,5,6,7""").fetchall()
 return jsonify(scope="EPV_PRODUCTION_AGGREGATE",counts=rows,note="No IP, cookies, user-agent, names, messages, dates or raw URLs are stored.")

if __name__=="__main__":
 ensure_schema()
 app.run(host="0.0.0.0",port=int(os.environ.get("PORT","10000")))
