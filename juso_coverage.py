"""Explicit coverage contract for the Juso daily search; no network or publication."""
import json
import os
import tempfile
from pathlib import Path
from datetime import date, timedelta

TOWN_GROUPS = (
    ("十三東",), ("十三本町",), ("十三元今里",), ("野中北",),
    ("野中南",), ("木川東",), ("木川西",), ("田川", "田川北"),
    ("新北野",), ("塚本",),
)
THIRD = {"yahoo", "athome", "nifty"}
STATES = {"not_run", "complete", "partial", "blocked"}


def plan(as_of, third="yahoo", last_normal=None, weekly=False):
    day = date.fromisoformat(as_of)
    if third not in THIRD:
        raise ValueError("unsupported third source")
    start = day - timedelta(days=29 if weekly else 13)
    if last_normal is not None:
        previous = date.fromisoformat(last_normal)
        if previous > day:
            raise ValueError("last normal date is in the future")
        start = min(start, previous)
    tasks = {}
    for source in ("suumo", "homes", third):
        tasks[f"P1:{source}"] = {"stage": "P1", "source": source}
        tasks[f"P3:{source}"] = {"stage": "P3", "source": source,
                                 "from": start.isoformat(), "to": as_of}
    for towns in TOWN_GROUPS:
        tasks["P2:" + towns[0]] = {"stage": "P2", "towns": list(towns)}
    if weekly:
        tasks["P3:past_buildings"] = {"stage": "P3", "from": start.isoformat(), "to": as_of}
        tasks["P3:direct_ads"] = {"stage": "P3", "from": start.isoformat(), "to": as_of}
    return {"as_of": as_of, "third": third, "last_normal": last_normal,
            "weekly": weekly, "tasks": tasks}


def assess(spec, results):
    """Complete means each planned public check was evidenced, not market completeness."""
    tasks = spec["tasks"]
    if not isinstance(results, dict) or set(results) - set(tasks):
        raise ValueError("unknown task IDs")
    statuses = {}
    for key, task in tasks.items():
        result = results.get(key, {"state": "not_run"})
        if not isinstance(result, dict) or result.get("state") not in STATES:
            raise ValueError(f"invalid result: {key}")
        state = result["state"]
        if state != "not_run" and not (isinstance(result.get("evidence"), str) and result["evidence"].strip()):
            raise ValueError(f"missing evidence: {key}")
        if state == "complete" and task["stage"] == "P3":
            try:
                start = date.fromisoformat(result["from"])
                end = date.fromisoformat(result["to"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"missing history bounds: {key}") from exc
            if start > date.fromisoformat(task["from"]) or end < date.fromisoformat(task["to"]) or end > date.fromisoformat(spec["as_of"]) or start > end:
                state = "partial"
        if state == "complete" and task.get("towns"):
            if not set(task["towns"]).issubset(result.get("towns_checked", [])):
                state = "partial"
        statuses[key] = state
    outstanding = {state: [key for key, value in sorted(statuses.items()) if value == state]
                   for state in ("not_run", "partial", "blocked")}
    return {"public_checks_complete": all(v == "complete" for v in statuses.values()),
            "market_coverage": "unknown", "statuses": statuses, "outstanding": outstanding}


def save_checkpoint(path, spec, results):
    """Atomic local save; caller must choose a non-public path."""
    payload = {"spec": spec, "results": results, "assessment": assess(spec, results)}
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    name = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=target.parent, delete=False) as tmp:
            name = tmp.name
            json.dump(payload, tmp, ensure_ascii=False, sort_keys=True)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(name, target)
    finally:
        if name and os.path.exists(name):
            os.unlink(name)
    if load_checkpoint(target) != payload:
        raise IOError("checkpoint read-back mismatch")
    return payload


def load_checkpoint(path):
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    spec = payload["spec"]
    expected = plan(spec["as_of"], spec["third"], spec["last_normal"], spec["weekly"])
    if spec != expected or payload["assessment"] != assess(spec, payload["results"]):
        raise ValueError("checkpoint validation failed")
    return payload
