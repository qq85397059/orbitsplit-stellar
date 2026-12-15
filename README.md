# OrbitSplit 🛰️

**Atomic split payments on Stellar, with an on-chain receipt.**

Creators, small teams and AI agents constantly need to split one incoming
payment between several people: 50% creator, 30% editor, 20% community fund.
Doing that as separate transfers is slow, non-atomic (one can fail after the
others succeed), and leaves no single artifact that proves the agreed split.

OrbitSplit turns a split into **one Stellar transaction**:

- N native-XLM `payment` operations — either everyone is paid or nobody is.
- Exact stroop-level math (largest-remainder rounding): payouts always sum
  to the total, even for awkward weights like 1:1:1 of 10 XLM.
- A `manage_data` receipt: SHA-256 of the canonical plan (labels, addresses,
  amounts), anchored in the same transaction so anyone can audit what was
  agreed vs. what was paid.
- Independent verification: re-read the transaction and its operations from
  Horizon and check the payments sum to the total.

Built for **Stellar Hacks: Full Orbit** (DoraHacks). It uses what Stellar
already does best — fast, cheap, multi-operation atomic transactions — for a
payments workflow that stablecoin/agent-payment growth in 2026 makes more
common every month.

## Verified on Stellar testnet ✅

A real end-to-end run (ephemeral Friendbot-funded accounts, 12.5 XLM split
50/30/20):

| | |
|---|---|
| Transaction | [`52974897d06c1815a66578f6c7109e37daf4126efcb974e198c0037d49b63264`](https://stellar.expert/explorer/testnet/tx/52974897d06c1815a66578f6c7109e37daf4126efcb974e198c0037d49b63264) |
| Ledger | 6257796 |
| Payments | 6.25 + 3.75 + 2.5 = 12.5 XLM in one tx |
| Receipt hash | `4355e08322223ea018b1fcb57befead1c0cb81f7260f3aab4b94dd019c170157` |
| Payer | `GB2IRXY2QMLO26PAR3EDAPARMULHD5AV3HIWNXADPVISTCUSBZAYWER5` |

Demo video (16s, slides): [`demo.mp4`](demo.mp4) in this repo.

Verify it yourself, no keys needed:

```bash
python3 -m orbitsplit verify 52974897d06c1815a66578f6c7109e37daf4126efcb974e198c0037d49b63264
```

## How to run

Requires Python 3.10+. One dependency (`stellar-sdk`).

```bash
git clone <this-repo> && cd orbitsplit
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

# 1) Full testnet demo: creates ephemeral accounts, funds them via
#    Friendbot, submits one atomic split tx, verifies via Horizon.
.venv/bin/python demo.py --total 12.5

# 2) Offline split plan (no network, no keys)
.venv/bin/python -m orbitsplit plan --total 100 \
  --to Creator:G...ADDRESS:50 --to Editor:G...ADDRESS:30 --to Fund:G...ADDRESS:20

# 3) Verify any OrbitSplit tx
.venv/bin/python -m orbitsplit verify <tx-hash>

# 4) Web split calculator
.venv/bin/python -m orbitsplit serve --port 8765   # http://localhost:8765

# Tests
.venv/bin/python -m unittest discover -s tests -v
```

No environment variables or secrets are required. Demo keys are generated in
memory per run, never written to disk, and hold only worthless testnet XLM.

## How it works

```
orbitsplit/core.py            exact split math, address validation, receipt hash (pure, tested)
orbitsplit/stellar_client.py  Friendbot funding, tx build/sign, RPC submit + poll, Horizon verify
orbitsplit/cli.py             plan | demo | verify | serve
web/index.html                split calculator UI (same largest-remainder math in JS)
tests/test_core.py            unit tests for amounts, splits, receipt hashing
```

Submission goes through Stellar RPC `sendTransaction` (works for classic
transactions too) with `getTransaction` polling; verification reads Horizon,
so the two paths cross-check each other.

## Who it is for

- **Creator teams** splitting revenue shares without a custodian.
- **DAOs / community funds** paying several contributors in one auditable tx.
- **AI agents** that receive one payment and must distribute it by rule —
  the receipt hash gives the agent's principal a verifiable audit trail.

## Honest scope

- Testnet demo with native XLM. The same code path works for issued assets
  (e.g. USDC) by swapping `Asset.native()` for an issued asset and adding
  trustlines — not implemented yet.
- No wallet UI / Freighter signing yet; the CLI signs with an in-memory
  keypair for the demo. Production use should sign in the user's wallet.
- Recipient labels live in the receipt hash preimage, not on-chain in plain
  text; share the plan JSON with recipients so they can recompute the hash.

## Roadmap

1. Issued-asset (USDC/EURC) splits with trustline checks.
2. Freighter/Varial wallet signing in the web UI.
3. Recurring splits via claimable balances for offline recipients.
4. Soroban contract variant for splits triggered by incoming payments.

## License

MIT
