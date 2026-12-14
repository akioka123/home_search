"""Environment-overridable screening criteria. All monetary values in 万円."""
import os
import re
import unicodedata
from dataclasses import dataclass, asdict
from decimal import Decimal, InvalidOperation

def number(value, integer=False):
    if isinstance(value, bool):
        raise ValueError("boolean is not numeric")
    try:
        n = Decimal(str(value))
        if not n.is_finite() or (integer and n != n.to_integral_value()):
            raise ValueError("invalid number")
        return int(n) if integer else n
    except (InvalidOperation, TypeError) as exc:
        raise ValueError("invalid number") from exc

def layout(value):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", str(value))).upper()

@dataclass(frozen=True)
class Criteria:
    max_price_man: int = 4000
    min_area_m2: Decimal = Decimal("68")
    min_ldk_jo: Decimal = Decimal("14")
    min_floor: int = 2
    min_built_year: int = 0
    preferred_built_year_min: int = 1995
    preferred_built_year_max: int = 2005
    max_built_year: int = 0
    layouts: tuple = ("3LDK", "4LDK", "5LDK", "2LDK+S", "3LDK+S", "4LDK+S", "2SLDK", "3SLDK", "4SLDK")
    renovated_target_man: int = 3800
    unrenovated_target_man: int = 3100
    preferred_floor: int = 4
    preferred_units: int = 50

    @classmethod
    def from_env(cls, env=None):
        env = os.environ if env is None else env
        defaults = cls()
        args = {}
        for name, default in asdict(defaults).items():
            key = "HOUSING_" + name.upper()
            val = env.get(key, "")
            if val == "":
                continue
            if isinstance(default, tuple):
                args[name] = tuple(dict.fromkeys(layout(x) for x in val.split(",") if x.strip()))
            else:
                args[name] = number(val, isinstance(default, int))
        c = cls(**args)
        if not c.layouts or min(c.max_price_man, c.min_area_m2, c.min_ldk_jo, c.min_floor, c.renovated_target_man, c.unrenovated_target_man, c.preferred_floor, c.preferred_units) <= 0:
            raise ValueError("positive screening thresholds and nonempty layouts required")
        if c.max_built_year and c.max_built_year < c.min_built_year:
            raise ValueError("max built year precedes min")
        if c.min_built_year < 0 or c.max_built_year < 0 or c.preferred_built_year_min <= 0 or c.preferred_built_year_max < c.preferred_built_year_min:
            raise ValueError("invalid year range")
        return c

    def public_dict(self):
        return {k: str(v) if isinstance(v, Decimal) else v for k, v in asdict(self).items()}

def evaluate(row, c):
    failed, pending, bonuses = [], [], []
    def check(key, predicate):
        v = row.get(key)
        if v is None or v == "":
            pending.append(key)
            return
        try:
            if not predicate(v):
                failed.append(key)
        except (ValueError, TypeError):
            pending.append(key)
    check("price_man", lambda v: 0 < number(v, True) <= c.max_price_man)
    check("area_m2", lambda v: number(v) >= c.min_area_m2)
    check("ldk_jo", lambda v: number(v) >= c.min_ldk_jo)
    check("floor", lambda v: number(v, True) >= c.min_floor)
    check("built_year", lambda v: number(v, True) > 0 and number(v, True) >= c.min_built_year and (not c.max_built_year or number(v, True) <= c.max_built_year))
    check("layout", lambda v: layout(v) in c.layouts)
    check("ownership", lambda v: v in ("freehold", "所有権"))
    if layout(row.get("layout", "")) in ("2LDK+S", "2SLDK"):
        check("service_room_usable", lambda v: v is True)
    # This engine covers all Yodogawa. Station walking time remains a separate observation.
    for key, threshold in (("floor", c.preferred_floor), ("total_units", c.preferred_units)):
        try:
            if number(row.get(key), True) >= threshold:
                bonuses.append(key)
        except ValueError:
            pass
    age_band = "unknown"
    try:
        year = number(row.get("built_year"), True)
        if year < c.preferred_built_year_min:
            age_band = "older_review"
        elif year <= c.preferred_built_year_max:
            age_band = "preferred"
        else:
            age_band = "newer"
    except ValueError:
        pass
    price_band = "unknown"
    if row.get("price_man") is not None:
        try:
            p = number(row["price_man"], True)
            condition = row.get("renovation", "unknown")
            if condition == "full":
                price_band = "within_target" if p <= c.renovated_target_man else "above_target"
            elif condition == "none":
                price_band = "within_target" if p <= c.unrenovated_target_man else "above_target"
            elif condition == "partial":
                price_band = "partial_renovation"
        except ValueError:
            pass
    return {"decision": "excluded" if failed else ("pending" if pending else "eligible"),
            "failed": failed, "pending": pending, "bonuses": bonuses, "price_band": price_band, "age_band": age_band}
