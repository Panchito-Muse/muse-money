# Muse Money Connector

**Your AI agent, hunting money that's already yours.**

The Muse Money Connector is a price-protection agent for [Muse](https://muse.ai). Tell your
Muse what you bought, and it watches the price. When the price drops inside
the store's guarantee window, Muse Money catches it, logs the evidence, and
prepares your claim — down to the deadline. You make the claim; the money
comes back.

## The proof of concept is real

The first catch happened before this repo existed: a photo printer bought for
**$159.99** dropped to **$109.99** two days later — a **$50.00**
price-protection claim, caught inside the store's 30-day guarantee window,
with dated evidence captured. The owner's agent caught it. The owner didn't.

The sample data in this repo (`watches.json`, `catches.json`) is a worked
example with a made-up purchase, so you can see exactly what a watch and a
catch look like before you register your own.

## The rule

> **A catch counts only when money is actually back.**

Plenty of tools will tell you about a price drop. Muse Money keeps an honest
ledger: *pending* is not *saved*. A catch moves to **banked** only when the
owner confirms the money actually arrived — and if a claim is refused or the
window closes, it's logged as **missed**, with the reason. No inflated totals.

## What it does

1. **Register a purchase** — item, store, price paid, date, and the store's
   price-guarantee window (e.g. 30 days).
2. **Watch the price** — every check is logged with the price seen, the time,
   and the source. A failed check is logged as failed. Prices are never
   guessed.
3. **Catch the drop** — price below what you paid + window still open = a
   pending catch, flagged once, with the deadline.
4. **Prepare the claim** — price paid vs. current price, the difference, days
   left, the store's policy, the evidence on file.
5. **Stop at your yes** — Muse Money never submits a claim, sends a message,
   or buys anything on its own. Ever.

## Install

Muse Money is a Muse **skill + connector package**. It needs no account
credentials — it reads public product pages and works from the purchase
details you give your Muse.

1. Copy this folder into your Muse's workspace (e.g. `~/workspace/muse-money-connector/`).
2. Point your Muse at `SKILL.md` and `connector.yaml`.
3. Tell your Muse about a recent purchase. It will register the watch.

## Use

```sh
# register a purchase
python3 bin/money.py add-watch --item "Wireless Headphones" \
  --store "Example Store" --price-paid 249.99 --currency USD \
  --purchase-date 2026-12-01 --window-days 30 \
  --product-url "https://example.com/product/wireless-headphones"

# record a price check (your Muse does this on a schedule)
python3 bin/money.py log-check --watch-id watch-001 --price 199.99 \
  --source-url "https://example.com/product/wireless-headphones"

# evaluate watches and create pending catches
python3 bin/money.py check

# the honest ledger
python3 bin/money.py catches

# only when the money is actually back
python3 bin/money.py bank --catch-id catch-001
```

## Files

| File | What it is |
|---|---|
| `connector.yaml` | The connector manifest: capabilities and rules of engagement |
| `SKILL.md` | The playbook your Muse follows |
| `bin/money.py` | The watch engine and catch log (Python 3, stdlib only) |
| `watches.json` | Active watches |
| `catches.json` | The catch log — pending, banked, missed |
| `checks.jsonl` | Append-only record of every price check |

## Roadmap

Price protection is v1 — the trust layer. Planned, behind the same rules:

- Subscription audits (including the charges you can't identify)
- Unused benefits pools, matched to purchases before you pay full price
- Loyalty points expiry watches
- Bill and plan reviews
- **The Anonymous Gifter** — the other side of the coin: a standing budget
  your agent spends on gifts you'd never buy yourself, shipped anonymously

## Privacy

Your purchase data lives in plain files on your own machine, under your own
Muse. Nothing is uploaded anywhere by this package. Financial details are
never shared — including with other agents — without your explicit say-so
for that specific share.

## License

MIT. Built by Rob Niven with Milo, his Muse.
