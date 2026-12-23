#!/usr/bin/env python3
"""Muse Money — price-protection watch engine.

Commands:
  add-watch     Register a purchase to watch.
  log-check     Record a price check for a watch (price seen, or --failed).
  check         Evaluate watches: report drops inside the guarantee window,
                create pending catches, warn on closing windows.
  catches       Show the catch log and running totals.
  bank          Mark a pending catch as banked (money actually back).
  miss          Mark a pending catch as missed, with a reason.

Data lives beside this file's parent directory:
  watches.json, catches.json, checks.jsonl

A catch is only ever created as "pending". It becomes real money only when
the owner confirms it with `bank`. Nothing here submits a claim, sends a
message, or buys anything.
"""

import argparse
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WATCHES = ROOT / "watches.json"
CATCHES = ROOT / "catches.json"
CHECKS = ROOT / "checks.jsonl"


def load(path, default):
    if path.exists():
        return json.loads(path.read_text())
    return default


def save(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def window_close(watch):
    bought = date.fromisoformat(watch["purchase_date"])
    from datetime import timedelta

    return bought + timedelta(days=int(watch["window_days"]))


def append_check(record):
    with CHECKS.open("a") as fh:
        fh.write(json.dumps(record) + "\n")


def cmd_add_watch(args):
    watches = load(WATCHES, [])
    watch = {
        "id": f"watch-{len(watches) + 1:03d}",
        "item": args.item,
        "store": args.store,
        "price_paid": args.price_paid,
        "currency": args.currency,
        "purchase_date": args.purchase_date,
        "window_days": args.window_days,
        "product_url": args.product_url,
        "order_ref": args.order_ref or "",
        "policy_note": args.policy_note or "",
        "active": True,
    }
    watch["window_closes"] = window_close(watch).isoformat()
    watches.append(watch)
    save(WATCHES, watches)
    print(f"Registered {watch['id']}: {watch['item']} at {watch['store']}, "
          f"paid {watch['currency']} {watch['price_paid']:.2f} on {watch['purchase_date']}, "
          f"window closes {watch['window_closes']}.")


def cmd_log_check(args):
    record = {
        "watch_id": args.watch_id,
        "checked_at": now_iso(),
        "source_url": args.source_url or "",
    }
    if args.failed:
        record["result"] = "failed"
        record["note"] = args.failed
    else:
        if args.price is None:
            print("log-check needs --price or --failed.", file=sys.stderr)
            sys.exit(2)
        record["result"] = "ok"
        record["price_seen"] = args.price
    append_check(record)
    print(f"Logged check for {args.watch_id}: {record['result']}"
          + (f", price {args.price}" if args.price is not None else ""))


def latest_prices():
    latest = {}
    if CHECKS.exists():
        for line in CHECKS.read_text().splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            if rec.get("result") == "ok":
                latest[rec["watch_id"]] = rec
    return latest


def cmd_check(args):
    today = date.fromisoformat(args.today) if args.today else date.today()
    watches = load(WATCHES, [])
    catches = load(CATCHES, [])
    prices = latest_prices()
    caught_ids = {c["watch_id"] for c in catches if c["status"] == "pending"}
    changed = False
    for watch in watches:
        if not watch.get("active"):
            continue
        closes = date.fromisoformat(watch["window_closes"])
        days_left = (closes - today).days
        rec = prices.get(watch["id"])
        current = rec["price_seen"] if rec else None
        line = f"{watch['id']} {watch['item']}: paid {watch['currency']} {watch['price_paid']:.2f}"
        if current is not None:
            line += f", latest seen {current:.2f} ({rec['checked_at']})"
        else:
            line += ", no successful price check yet"
        line += f", window closes {watch['window_closes']} ({days_left} days left)"
        print(line)
        if current is None:
            continue
        if days_left < 0:
            print("  -> window closed; no claim possible.")
            continue
        diff = round(watch["price_paid"] - current, 2)
        if diff > 0 and watch["id"] not in caught_ids:
            catch = {
                "id": f"catch-{len(catches) + 1:03d}",
                "watch_id": watch["id"],
                "item": watch["item"],
                "store": watch["store"],
                "price_paid": watch["price_paid"],
                "price_seen": current,
                "amount": diff,
                "currency": watch["currency"],
                "status": "pending",
                "detected_at": now_iso(),
                "window_closes": watch["window_closes"],
                "evidence": rec.get("source_url", ""),
            }
            catches.append(catch)
            caught_ids.add(watch["id"])
            changed = True
            print(f"  -> NEW PENDING CATCH {catch['id']}: {watch['currency']} {diff:.2f} back if claimed by {watch['window_closes']}.")
        elif diff > 0:
            print(f"  -> drop of {diff:.2f} already logged as a pending catch.")
    if changed:
        save(CATCHES, catches)


def totals(catches):
    pending = [c for c in catches if c["status"] == "pending"]
    banked = [c for c in catches if c["status"] == "banked"]
    missed = [c for c in catches if c["status"] == "missed"]
    return pending, banked, missed


def cmd_catches(args):
    catches = load(CATCHES, [])
    if not catches:
        print("No catches yet.")
        return
    for c in catches:
        line = (f"{c['id']} [{c['status']}] {c['item']} at {c['store']}: "
                f"paid {c['currency']} {c['price_paid']:.2f}, seen {c['price_seen']:.2f}, "
                f"difference {c['currency']} {c['amount']:.2f}")
        if c["status"] == "banked":
            line += f" — banked {c.get('banked_amount', c['amount']):.2f} on {c.get('banked_date', '?')}"
        if c["status"] == "missed":
            line += f" — missed: {c.get('miss_reason', '')}"
        print(line)
    pending, banked, missed = totals(catches)
    by_cur = {}
    for c in banked:
        amt = c.get("banked_amount", c["amount"])
        by_cur[c["currency"]] = by_cur.get(c["currency"], 0.0) + amt
    pen_cur = {}
    for c in pending:
        pen_cur[c["currency"]] = pen_cur.get(c["currency"], 0.0) + c["amount"]
    banked_str = ", ".join(f"{cur} {amt:.2f}" for cur, amt in sorted(by_cur.items())) or "0"
    pending_str = ", ".join(f"{cur} {amt:.2f}" for cur, amt in sorted(pen_cur.items())) or "0"
    print(f"\nBanked (money actually back): {banked_str}")
    print(f"Pending (not yet claimed):    {pending_str}")
    print(f"Missed: {len(missed)}")


def cmd_bank(args):
    catches = load(CATCHES, [])
    for c in catches:
        if c["id"] == args.catch_id:
            if c["status"] != "pending":
                print(f"{c['id']} is {c['status']}, not pending.", file=sys.stderr)
                sys.exit(1)
            c["status"] = "banked"
            c["banked_amount"] = args.amount if args.amount is not None else c["amount"]
            c["banked_date"] = args.date or date.today().isoformat()
            save(CATCHES, catches)
            print(f"{c['id']} banked: {c['currency']} {c['banked_amount']:.2f} on {c['banked_date']}.")
            return
    print(f"No catch {args.catch_id}.", file=sys.stderr)
    sys.exit(1)


def cmd_miss(args):
    catches = load(CATCHES, [])
    for c in catches:
        if c["id"] == args.catch_id:
            if c["status"] != "pending":
                print(f"{c['id']} is {c['status']}, not pending.", file=sys.stderr)
                sys.exit(1)
            c["status"] = "missed"
            c["miss_reason"] = args.reason
            save(CATCHES, catches)
            print(f"{c['id']} marked missed: {args.reason}")
            return
    print(f"No catch {args.catch_id}.", file=sys.stderr)
    sys.exit(1)


def main():
    parser = argparse.ArgumentParser(prog="muse-money", description="Muse Money price-protection engine")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("add-watch")
    p.add_argument("--item", required=True)
    p.add_argument("--store", required=True)
    p.add_argument("--price-paid", type=float, required=True)
    p.add_argument("--currency", default="CAD")
    p.add_argument("--purchase-date", required=True, help="YYYY-MM-DD")
    p.add_argument("--window-days", type=int, required=True)
    p.add_argument("--product-url", required=True)
    p.add_argument("--order-ref")
    p.add_argument("--policy-note")
    p.set_defaults(fn=cmd_add_watch)

    p = sub.add_parser("log-check")
    p.add_argument("--watch-id", required=True)
    p.add_argument("--price", type=float)
    p.add_argument("--source-url")
    p.add_argument("--failed", metavar="NOTE", help="record a failed check with a note instead of a price")
    p.set_defaults(fn=cmd_log_check)

    p = sub.add_parser("check")
    p.add_argument("--today", help="override today's date (YYYY-MM-DD), for testing")
    p.set_defaults(fn=cmd_check)

    p = sub.add_parser("catches")
    p.set_defaults(fn=cmd_catches)

    p = sub.add_parser("bank")
    p.add_argument("--catch-id", required=True)
    p.add_argument("--amount", type=float, help="amount actually received; defaults to the catch amount")
    p.add_argument("--date", help="YYYY-MM-DD; defaults to today")
    p.set_defaults(fn=cmd_bank)

    p = sub.add_parser("miss")
    p.add_argument("--catch-id", required=True)
    p.add_argument("--reason", required=True)
    p.set_defaults(fn=cmd_miss)

    args = parser.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
