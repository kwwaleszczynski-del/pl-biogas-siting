"""Client for the GUS Local Data Bank API (BDL, https://bdl.stat.gov.pl/api/v1).

Without a key the API allows 1000 requests per 12 hours per IP address, so every response is cached on disk
and a request is never repeated. A key (free registration) can be passed in the environment variable
``BDL_API_KEY``; it is sent as the ``X-ClientId`` header and never written anywhere.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from pathlib import Path

import pandas as pd
import requests

API = "https://bdl.stat.gov.pl/api/v1"
log = logging.getLogger(__name__)


class RateLimited(RuntimeError):
    pass


class Client:
    def __init__(self, cache_dir: Path, offline: bool = False, pause: float = 0.6):
        self.cache = Path(cache_dir)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.offline = offline
        self.pause = pause
        self.session = requests.Session()
        key = os.environ.get("BDL_API_KEY")
        if key:
            self.session.headers["X-ClientId"] = key
        self.requests_made = 0

    def get(self, path: str, **params) -> dict:
        params = {"format": "json", "lang": "pl", **params}
        query = "&".join(f"{k}={v}" for k, v in sorted(params.items()) if not isinstance(v, (list, tuple)))
        query += "".join(f"&{k}={x}" for k, v in sorted(params.items()) if isinstance(v, (list, tuple)) for x in v)
        key = hashlib.sha1(f"{path}?{query}".encode()).hexdigest()[:20]
        f = self.cache / f"{key}.json"
        if f.exists():
            return json.loads(f.read_text(encoding="utf-8"))
        if self.offline:
            raise FileNotFoundError(f"not cached: {path}?{query}")
        time.sleep(self.pause)
        r = self.session.get(f"{API}/{path}?{query}", timeout=60)
        self.requests_made += 1
        if r.status_code == 429:
            raise RateLimited(f"BDL limit reached after {self.requests_made} requests: "
                              f"{r.text.strip()[:200]} Retry-After: {r.headers.get('Retry-After')}")
        r.raise_for_status()
        data = r.json()
        f.write_text(json.dumps({"_url": f"{path}?{query}", **data}, ensure_ascii=False), encoding="utf-8")
        return data

    def variables(self, subject_id: str) -> pd.DataFrame:
        out, page = [], 0
        while True:
            d = self.get("variables", **{"subject-id": subject_id, "page-size": 100, "page": page})
            out.extend(d["results"])
            if (page + 1) * 100 >= d.get("totalRecords", 0):
                break
            page += 1
        return pd.DataFrame(out)

    def by_variable(self, var_id: int, year: int | list[int], unit_level: int) -> pd.DataFrame:
        """All units of one level for one variable: columns unit_id, name, year, value."""
        years = year if isinstance(year, list) else [year]
        rows, page = [], 0
        while True:
            d = self.get(f"data/by-variable/{var_id}", **{"unit-level": unit_level, "year": years,
                                                           "page-size": 100, "page": page})
            for u in d["results"]:
                for v in u["values"]:
                    rows.append({"unit_id": u["id"], "name": u["name"], "year": int(v["year"]), "value": v["val"]})
            if (page + 1) * 100 >= d.get("totalRecords", 0):
                break
            page += 1
        return pd.DataFrame(rows)


def teryt7(unit_id: str) -> str:
    """BDL unit id of a gmina -> 7-digit TERYT: '071412865011' -> '1465011'."""
    return unit_id[2:4] + unit_id[7:9] + unit_id[9:11] + unit_id[11]


def teryt_voivodeship(unit_id: str) -> str:
    """BDL unit id of a voivodeship -> 2-digit TERYT: '011200000000' -> '12'."""
    return unit_id[2:4]
