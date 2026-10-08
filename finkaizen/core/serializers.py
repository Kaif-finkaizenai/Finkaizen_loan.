from datetime import date, datetime
from sqlalchemy import inspect


def row(obj, exclude: tuple = ()) -> dict | None:
    if obj is None:
        return None
    out = {}
    for c in inspect(obj).mapper.column_attrs:
        if c.key in exclude:
            continue
        v = getattr(obj, c.key)
        out[c.key] = v.isoformat() if isinstance(v, (date, datetime)) else v
    return out


def rows(objs, exclude: tuple = ()) -> list[dict]:
    return [row(o, exclude) for o in objs]


def mask_pan(p: str) -> str:
    return p[:2] + "••••••" + p[-2:]
