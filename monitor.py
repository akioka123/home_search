"""Conservative observation/diff engine. No portal crawling or publication."""
import argparse
import json
import re
import unicodedata
from pathlib import Path
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit

CONFIG = Path(__file__).parent / "config/yodogawa.json"
CONFIG_DATA = json.loads(CONFIG.read_text(encoding="utf-8"))
TOWNS = CONFIG_DATA["towns"]
STATUSES = {"advertised", "ended", "sold", "unverified"}

def norm(value):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", str(value)).replace("塚", "塚")).casefold()

def plan():
    return [{"town": town, "query": f"大阪市淀川区 {town} 中古マンション 新着 価格改定", "status": "not_run"} for town in TOWNS]

def observation(row):
    required = ("source", "url", "observed_on", "town", "building", "status", "evidence")
    if any(not row.get(k) for k in required):
        raise ValueError("missing provenance or identity")
    if row["town"] not in TOWNS or row["status"] not in STATUSES:
        raise ValueError("outside scope or invalid status")
    u = urlsplit(row["url"])
    if u.scheme != "https" or not u.hostname:
        raise ValueError("HTTPS evidence URL required")
    date.fromisoformat(row["observed_on"])
    r = dict(row)
    r["verified"] = row["evidence"] == "individual" and row.get("freshness") == "confirmed"
    if r["verified"] and row["status"] == "advertised":
        if row.get("price_man") is None:
            raise ValueError("advertised requires price")
    if row.get("price_man") is not None:
        if type(row["price_man"]) is not int or row["price_man"] <= 0:
            raise ValueError("positive integer price in ten-thousand yen required")
    for k in ("floor", "area_m2"):
        if row.get(k) is not None:
            try:
                v = Decimal(str(row[k]))
                if not v.is_finite() or (k == "area_m2" and v <= 0):
                    raise ValueError(k)
                if k == "floor" and v != v.to_integral_value():
                    raise ValueError(k)
            except InvalidOperation as exc:
                raise ValueError(k) from exc
    for k in ("publication_on", "expires_on"):
        if row.get(k):
            date.fromisoformat(row[k])
    if r.get("expires_on") and r["expires_on"] < r["observed_on"]:
        r["verified"] = False
    return r

def identity(r):
    # Without exact unit number or a sufficiently complete fingerprint,
    # do not merge across brokers or infer a price change.
    if r.get("unit"):
        return ("unit", norm(r["town"]), norm(r["building"]), norm(r["unit"]))
    return None

def compare(old_rows, new_rows):
    old = [observation(r) for r in old_rows]
    new = [observation(r) for r in new_rows]
    index = {}
    for r in old:
        k = identity(r)
        if k and r["verified"]:
            index.setdefault(k, []).append(r)
    groups = {}
    events = []
    for r in new:
        k = identity(r)
        if not r["verified"] or k is None:
            events.append({"kind":"verification_pending","url":r["url"]})
            continue
        groups.setdefault(k, []).append(r)
    for k, rows in groups.items():
        prices = {r.get("price_man") for r in rows if r["status"]=="advertised"}
        states = {r["status"] for r in rows}
        if len(prices)>1 or len(states)>1:
            events.append({"kind":"conflict","key":list(k),"urls":[r["url"] for r in rows]})
            continue
        r = max(rows, key=lambda x:x["observed_on"])
        history = index.get(k, [])
        if not history:
            kind = "first_observed" if r["status"]=="advertised" else "status_observed"
        else:
            last_day = max(x["observed_on"] for x in history)
            latest = [x for x in history if x["observed_on"]==last_day]
            if len({(x["status"],x.get("price_man")) for x in latest})>1:
                events.append({"kind":"baseline_conflict","key":list(k),"url":r["url"]})
                continue
            p = latest[0]
            if r["observed_on"] < p["observed_on"]:
                kind = "stale_observation"
            elif r["status"]=="advertised" and p["status"]=="ended":
                kind = "reappeared"
            elif r["status"]!=p["status"]:
                kind = "explicit_status_change"
            elif r["status"]=="advertised" and r["price_man"] < p["price_man"]:
                kind = "price_drop"
            elif r["status"]=="advertised" and r["price_man"] > p["price_man"]:
                kind = "price_increase"
            else:
                continue
        events.append({"kind":kind,"key":list(k),"url":r["url"],"price_man":r.get("price_man")})
    # No observed row never means sold/ended.
    return events

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--plan", action="store_true")
    p.add_argument("--previous", type=Path)
    p.add_argument("--current", type=Path)
    p.add_argument("--output", type=Path)
    a = p.parse_args()
    if a.plan:
        report = {"district":CONFIG_DATA["district"],"town_count":len(TOWNS),"chome_count":sum(TOWNS.values()),"coverage":"not_run","queries":plan()}
    elif a.previous and a.current:
        report = {"coverage":"unknown", "events":compare(json.loads(a.previous.read_text(encoding="utf-8")), json.loads(a.current.read_text(encoding="utf-8")))}
    else:
        p.error("choose --plan or --previous and --current")
    data = json.dumps(report,ensure_ascii=False,indent=2)
    if a.output:
        a.output.parent.mkdir(parents=True,exist_ok=True)
        a.output.write_text(data+"\n",encoding="utf-8")
    else:
        print(data)

if __name__=="__main__":
    main()
