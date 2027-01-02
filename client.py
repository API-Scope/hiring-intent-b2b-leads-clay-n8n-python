#!/usr/bin/env python3
"""Hiring-Intent Outbound Pipeline (ATS Jobs -> MX-Verified Leads) for Clay & n8n.

Usage:
    export APIFY_TOKEN="apify_api_..."
    python client.py --query "account executive" --countries US,GB,DE --only-new --out hiring_leads.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import urllib.request
from typing import Any

STANDBY_URL = "https://api.apify.com/v2/acts/api_scope~career-site-ats-jobs-api/run-sync-get-dataset-items"


def fetch_hiring_companies(
    token: str,
    query: str = "",
    countries: list[str] | None = None,
    min_open_roles: int = 2,
    only_email: bool = True,
    running_ads: bool = False,
    limit: int = 100,
    only_new: bool = True,
    state_key: str = "clay_outbound",
) -> list[dict[str, Any]]:
    payload = {
        "mode": "hiring_companies",
        "query": query,
        "countries": countries or [],
        "only_with_email": only_email,
        "only_running_google_ads": running_ads,
        "limit": limit,
        "only_new": only_new,
        "state_key": state_key,
    }
    req = urllib.request.Request(
        STANDBY_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    items = data if isinstance(data, list) else (data.get("items") or [])
    return [r for r in items if int(r.get("openJobsCount") or r.get("open_jobs_count") or 0) >= min_open_roles]


def main() -> None:
    ap = argparse.ArgumentParser(description="Export hiring companies with MX-verified emails for Clay / n8n.")
    ap.add_argument("--query", default="", help="Role intent keyword (e.g. 'sales', 'devops', 'shopify')")
    ap.add_argument("--countries", default="", help="Comma-separated ISO-2 codes (e.g. US,GB,DE)")
    ap.add_argument("--min-roles", type=int, default=2, help="Minimum active open roles per company")
    ap.add_argument("--include-no-email", action="store_true", help="Include firms without MX emails")
    ap.add_argument("--running-ads", action="store_true", help="Only firms actively running Google Ads")
    ap.add_argument("--limit", type=int, default=50)
    ap.add_argument("--only-new", action="store_true", help="Skip companies sent in prior runs")
    ap.add_argument("--state-key", default="clay_outbound")
    ap.add_argument("--out", default="", help="Write Clay/n8n CSV output")
    args = ap.parse_args()

    token = os.environ.get("APIFY_TOKEN", "").strip()
    if not token:
        raise SystemExit("Set APIFY_TOKEN first (free trial: https://apify.com/api_scope/career-site-ats-jobs-api)")

    countries = [c.strip().upper() for c in args.countries.split(",") if c.strip()]
    rows = fetch_hiring_companies(
        token=token,
        query=args.query,
        countries=countries,
        min_open_roles=args.min_roles,
        only_email=not args.include_no_email,
        running_ads=args.running_ads,
        limit=args.limit,
        only_new=args.only_new,
        state_key=args.state_key,
    )

    if args.out:
        cols = ["companyName", "domain", "primaryEmail", "mxProvider", "atsProvider", "openJobsCount", "countryCode"]
        with open(args.out, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            for r in rows:
                w.writerow({k: r.get(k, "") for k in cols})
        print(f"Exported {len(rows)} hiring-intent leads -> {args.out}")
    else:
        print(json.dumps(rows, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
