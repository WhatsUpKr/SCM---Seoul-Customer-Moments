"""Join 4: reverse ETL, BigQuery -> OneSignal.

The warehouse decides who belongs to which audience; the messaging tool only
executes. This script does the job a reverse ETL tool (Hightouch, Census)
would do, in plain Python, run by hand from GitHub Actions:

  1. Model: one SQL query on the brand's dataset (scm_brand) turns each
     customer into a few tags. The hidden truth (scm_truth) is never read.
  2. Sync: each customer is upserted in OneSignal by external ID with those
     tags (Create user API; an existing external ID gets its tags merged).

Tags (strings, as OneSignal requires):
  scm_control          "1" if the customer is in the silent control group
  scm_new_address      "1" if the brand saw a new delivery address this week
  scm_moving_audience  "1" if new address AND not in the control group:
                       the audience of the "moving house" message
  scm_district         the customer's district

No message is sent: the OneSignal app has no channel switched on.

Usage:
  python join4/sync_onesignal.py --dry-run     # rows rebuilt locally, nothing sent
  python join4/sync_onesignal.py               # in GitHub Actions: BigQuery (WIF) + ONESIGNAL_API_KEY
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "join2"))

PROJECT = "scm-seoul"
LOCATION = "EU"
APP_ID = "21ca56ad-567a-4633-a671-1f9a11a82dcd"   # public identifier, not a secret
API = f"https://api.onesignal.com/apps/{APP_ID}/users"
MAX_USERS = 1000    # free plan stays well under its limits; refuse anything bigger
TAG_KEYS = ("scm_control", "scm_new_address", "scm_moving_audience", "scm_district")

# The audience model, in the warehouse. Only scm_brand is read.
MODEL_SQL = f"""
SELECT user_id,
       district,
       in_control_group,
       new_address_signal,
       new_address_signal AND NOT in_control_group AS moving_audience
FROM `{PROJECT}.scm_brand.customers`
ORDER BY user_id"""


def tags_for(row: dict) -> dict[str, str]:
    """Warehouse row -> OneSignal tags. Same rule as MODEL_SQL for local runs."""
    moving = bool(row["new_address_signal"]) and not bool(row["in_control_group"])
    return {
        "scm_control": "1" if row["in_control_group"] else "0",
        "scm_new_address": "1" if row["new_address_signal"] else "0",
        "scm_moving_audience": "1" if moving else "0",
        "scm_district": row["district"],
    }


def payload_for(row: dict) -> dict:
    return {"identity": {"external_id": row["user_id"]}, "properties": {"tags": tags_for(row)}}


def rows_from_warehouse() -> list[dict]:
    from google.cloud import bigquery
    client = bigquery.Client(project=PROJECT, location=LOCATION)
    table = client.get_table(f"{PROJECT}.scm_brand.customers")
    if "new_address_signal" not in {f.name for f in table.schema}:
        sys.exit("scm_brand.customers has no new_address_signal column: run Join 3 first, then Join 4.")
    return [dict(r.items()) for r in client.query(MODEL_SQL).result()]


def rows_local() -> list[dict]:
    """The same customers Join 3 loads, rebuilt from the latest run (no cloud call)."""
    from join3.load_bigquery import build_rows
    return sorted(build_rows()[("scm_brand", "customers")], key=lambda c: c["user_id"])


def upsert(payload: dict, key: str, tries: int = 4) -> int:
    body = json.dumps(payload).encode()
    for attempt in range(tries):
        req = urllib.request.Request(API, data=body, method="POST", headers={
            "Authorization": f"Key {key}", "Content-Type": "application/json", "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status
        except urllib.error.HTTPError as e:
            if e.code == 429 or e.code >= 500:
                time.sleep(2 ** attempt)
                continue
            return e.code
        except urllib.error.URLError:
            time.sleep(2 ** attempt)
    return 0


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    rows = rows_local() if args.dry_run else rows_from_warehouse()
    if len(rows) > MAX_USERS:
        sys.exit(f"Refused: {len(rows)} customers is above the cap of {MAX_USERS}.")
    tags = [tags_for(r) for r in rows]
    count = {k: sum(t[k] == "1" for t in tags) for k in TAG_KEYS if k != "scm_district"}
    lines = [f"## Join 4: reverse ETL, {'local rows' if args.dry_run else 'BigQuery'} -> OneSignal", "",
             f"- Customers: {len(rows)}",
             f"- In the control group: {count['scm_control']}",
             f"- New delivery address seen: {count['scm_new_address']}",
             f"- Audience of the moving message (new address, not in control): {count['scm_moving_audience']}"]

    if args.dry_run:
        lines += ["", "Dry run: nothing sent. First payload:", "",
                  "```json", json.dumps(payload_for(rows[0]), indent=1), "```"]
    else:
        key = os.environ.get("ONESIGNAL_API_KEY")
        if not key:
            sys.exit("ONESIGNAL_API_KEY is not set.")
        failed = []
        for row in rows:
            status = upsert(payload_for(row), key)
            if not 200 <= status < 300:
                failed.append((row["user_id"], status))
            time.sleep(0.05)
        lines += [f"- Synced to OneSignal: {len(rows) - len(failed)} of {len(rows)}"]
        if failed:
            lines += [f"- Failed: {len(failed)}, first ones: {failed[:5]}"]

    summary = "\n".join(lines)
    print(summary)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write(summary + "\n")
    if not args.dry_run and failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
