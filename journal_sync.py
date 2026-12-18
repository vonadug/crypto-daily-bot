"""Private, read-only journal fetch. The credential is used only in this step."""
import hashlib
import hmac
import json
import math
import os
from pathlib import Path
import re
import time
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.parse import urlparse

ALLOWED = {
    "trading212": set("VUSA.L VUSA.AS IONQ ABEA.DE AAPL NVD.DE AMZ.DE RGTI MSF.DE QBTS KEE.F WQTM.DE ABBN.SW FLRK.L SU.PA ASML.AS SIE.DE FB2A.DE VWCE.DE".split()),
    "crypto": set("TRX SOL ETH BNB ADA BTC".split()),
    "swedbank": set("STAB55 SAB50 DIN18 ROB-TECH".split()),
}

class AppsScriptRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlparse(newurl)
        if code not in (301, 302, 303) or target.scheme != "https" or target.netloc != "script.googleusercontent.com":
            raise ValueError
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def validate(rows):
    if not isinstance(rows, list) or len(rows) > 5000:
        raise ValueError
    for account, ticker, qty, cents, currency in rows:
        if ticker not in ALLOWED.get(account, set()) or currency != "EUR":
            raise ValueError
        if type(qty) not in (int,float) or not math.isfinite(qty) or not (0 < qty <= 100_000_000):
            raise ValueError
        if cents is not None and (type(cents) is not int or not (0 < cents <= 100_000_000)):
            raise ValueError
    return rows

def fetch():
    cfg = json.loads(os.environ["INVEST_JOURNAL_CONFIG"])
    endpoint, key = cfg["endpoint"], cfg["key"]
    if not re.fullmatch(r"https://script.google.com/macros/s/[a-zA-Z0-9_-]+/exec", endpoint):
        raise ValueError
    if not re.fullmatch(r"[a-f0-9]{64}", key):
        raise ValueError
    ts, msg = time.time_ns() // 1_000_000, '{"op":"read"}'
    sig = hmac.new(key.encode(), f"{ts}.{msg}".encode(), hashlib.sha256).hexdigest()
    request = Request(endpoint, json.dumps(dict(ts=ts,msg=msg,sig=sig)).encode(),
                      {"Content-Type": "application/json"}, method="POST")
    with build_opener(AppsScriptRedirect()).open(request, timeout=16) as result:
        response = json.loads(result.read(1_000_000))
    if response.get("ok") is not True:
        raise ValueError
    return validate(response["purchases"])

def write_snapshot(rows):
    path = Path(os.environ["RUNNER_TEMP"]) / "investment-journal.json"
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600),"w") as f:
        json.dump(rows,f)

if __name__ == "__main__":
    try:
        try:
            rows = fetch()
        except (OSError, ValueError):
            time.sleep(2)
            rows = fetch()
        write_snapshot(rows)
    except Exception:
        raise SystemExit("Investment journal unavailable; no stale report will be sent.") from None
    print("Private investment journal authenticated and validated.")
