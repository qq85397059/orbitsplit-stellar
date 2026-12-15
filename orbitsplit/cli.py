"""OrbitSplit CLI: plan | demo | verify | serve"""
from __future__ import annotations

import argparse
import json
import sys

from .core import Recipient, plan_split, receipt_hash


def _parse_recipients(specs: list[str]) -> list[Recipient]:
    out = []
    for spec in specs:
        parts = spec.split(":")
        if len(parts) != 3:
            raise SystemExit(f"--to must be label:ADDRESS:weight, got {spec!r}")
        label, address, weight = parts
        out.append(Recipient(label, address, int(weight)))
    return out


def cmd_plan(args: argparse.Namespace) -> int:
    payouts = plan_split(args.total, _parse_recipients(args.to))
    for p in payouts:
        print(f"{p.label:16} {p.address}  weight={p.weight:<4} {p.xlm} XLM ({p.stroops} stroops)")
    print(f"total            {args.total} XLM  receipt={receipt_hash(args.total, payouts, args.note)}")
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    """End-to-end testnet demo with ephemeral, Friendbot-funded accounts.

    Keys are generated in memory for this run only, never written to disk,
    and hold only worthless testnet XLM.
    """
    from stellar_sdk import Keypair

    from .stellar_client import execute_split, fund_testnet_account, verify_transaction

    payer = Keypair.random()
    people = [("Creator", 50), ("Editor", 30), ("Community fund", 20)]
    recipients = []
    print("1) Creating ephemeral testnet accounts + Friendbot funding ...")
    fund_testnet_account(payer.public_key)
    print(f"   payer     {payer.public_key}")
    for label, weight in people:
        kp = Keypair.random()
        fund_testnet_account(kp.public_key)
        recipients.append(Recipient(label, kp.public_key, weight))
        print(f"   {label:16} {kp.public_key}  weight={weight}")

    payouts = plan_split(args.total, recipients)
    print(f"\n2) Split plan for {args.total} XLM (exact, stroop-level):")
    for p in payouts:
        print(f"   {p.label:16} {p.xlm} XLM")

    print("\n3) Submitting ONE atomic transaction (3 payments + receipt hash) ...")
    result = execute_split(payer, args.total, payouts)
    print(f"   tx hash   {result['hash']}")
    print(f"   ledger    {result['ledger']}  successful={result['successful']}")
    print(f"   receipt   {result['receipt_hash']}")

    print("\n4) Verifying independently via Horizon ...")
    report = verify_transaction(result["hash"])
    print(json.dumps(report, indent=2))
    assert report["successful"] and len(report["payments"]) == 3
    print("\nOK: atomic split verified on Stellar testnet.")
    print(f"Explorer: {report['explorer']}")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    from .stellar_client import verify_transaction

    print(json.dumps(verify_transaction(args.tx_hash), indent=2))
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    import functools
    import http.server
    import pathlib

    web = pathlib.Path(__file__).resolve().parent.parent / "web"
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(web))
    print(f"OrbitSplit UI at http://localhost:{args.port} (Ctrl+C to stop)")
    http.server.HTTPServer(("127.0.0.1", args.port), handler).serve_forever()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="orbitsplit", description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("plan", help="compute an exact split, offline")
    p.add_argument("--total", required=True, help="total XLM, e.g. 12.5")
    p.add_argument("--to", action="append", required=True,
                   help="label:G...ADDRESS:weight (repeatable)")
    p.add_argument("--note", default="")
    p.set_defaults(fn=cmd_plan)

    p = sub.add_parser("demo", help="run the full testnet demo")
    p.add_argument("--total", default="12.5")
    p.set_defaults(fn=cmd_demo)

    p = sub.add_parser("verify", help="verify a tx hash via Horizon")
    p.add_argument("tx_hash")
    p.set_defaults(fn=cmd_verify)

    p = sub.add_parser("serve", help="serve the split-calculator web UI")
    p.add_argument("--port", type=int, default=8765)
    p.set_defaults(fn=cmd_serve)

    args = parser.parse_args(argv)
    try:
        return args.fn(args)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
