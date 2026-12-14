"""Process permitted observation JSON, maintain append-only SQLite history.
No automatic scraping. No market coverage is inferred from inputs.
"""
import argparse
import hashlib
import json
import sqlite3
from pathlib import Path
from datetime import datetime, timezone
from criteria import Criteria, evaluate
from monitor import observation, compare

def canonical(row):
    return json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

def run(input_path, db_path, report_path, criteria=None):
    c = criteria or Criteria.from_env()
    raw = json.loads(Path(input_path).read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("input must be an array of observation objects")
    good, errors = [], []
    for i, row in enumerate(raw):
        try:
            if not isinstance(row, dict):
                raise ValueError("not an object")
            good.append(observation(row))
        except (ValueError, TypeError, KeyError) as exc:
            errors.append({"index": i, "error": str(exc)})
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as db:
        db.execute("CREATE TABLE IF NOT EXISTS observations (digest TEXT PRIMARY KEY, payload TEXT NOT NULL)")
        previous = [json.loads(r[0]) for r in db.execute("SELECT payload FROM observations")]
        seen = {hashlib.sha256(canonical(r).encode()).hexdigest() for r in previous}
        fresh = []
        for row in good:
            digest = hashlib.sha256(canonical(row).encode()).hexdigest()
            if digest not in seen:
                seen.add(digest)
                fresh.append(row)
        events = compare(previous, fresh)
        db.executemany("INSERT OR IGNORE INTO observations VALUES (?,?)", [(hashlib.sha256(canonical(r).encode()).hexdigest(), canonical(r)) for r in fresh])
        count = db.execute("SELECT COUNT(*) FROM observations").fetchone()[0]
    report = {"generated_at":datetime.now(timezone.utc).isoformat(),
              "coverage":"unknown", "criteria":c.public_dict(),
              "input_count":len(raw),"valid_count":len(good),"new_observation_count":len(fresh),
              "history_count":count,"errors":errors,"events":events,
              "screening":[{"url":r["url"],"verified":r["verified"],"result":evaluate(r,c)} for r in good if r["status"]=="advertised"]}
    target=Path(report_path)
    target.parent.mkdir(parents=True,exist_ok=True)
    tmp=target.with_suffix(target.suffix+".tmp")
    tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    tmp.replace(target)
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--input", required=True)
    p.add_argument("--db", default="data/history.sqlite3")
    p.add_argument("--output", default="reports/latest.json")
    a=p.parse_args()
    report=run(a.input,a.db,a.output)
    print(json.dumps({k:report[k] for k in ("coverage","input_count","valid_count","new_observation_count","history_count")}))
    if report["errors"]: raise SystemExit(2)
