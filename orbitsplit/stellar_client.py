"""Stellar testnet integration: Friendbot funding, atomic split tx, verify."""
from __future__ import annotations

import json
import time
import urllib.request

from stellar_sdk import Asset, Keypair, Network, Server, TransactionBuilder

from .core import Payout, receipt_hash, stroops_to_xlm

HORIZON_TESTNET = "https://horizon-testnet.stellar.org"
RPC_TESTNET = "https://soroban-testnet.stellar.org"
FRIENDBOT = "https://friendbot.stellar.org"


_UA = {"User-Agent": "OrbitSplit/0.1 (+https://stellar.org)"}


def fund_testnet_account(public_key: str) -> dict:
    req = urllib.request.Request(f"{FRIENDBOT}?addr={public_key}", headers=_UA)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def execute_split(
    payer: Keypair,
    total_xlm: str,
    payouts: list[Payout],
    note: str = "OrbitSplit demo",
    horizon_url: str = HORIZON_TESTNET,
) -> dict:
    """Submit ONE atomic transaction: N payment ops + receipt manage_data.

    Either every recipient is paid or nobody is — that atomicity is the
    product. The receipt hash binds labels/weights/amounts to the tx.
    """
    server = Server(horizon_url)
    source = server.load_account(payer.public_key)
    digest = receipt_hash(total_xlm, payouts, note)
    builder = TransactionBuilder(
        source_account=source,
        network_passphrase=Network.TESTNET_NETWORK_PASSPHRASE,
        base_fee=100,
    ).add_text_memo("OrbitSplit")
    for p in payouts:
        builder.append_payment_op(
            destination=p.address,
            asset=Asset.native(),
            amount=stroops_to_xlm(p.stroops),
        )
    builder.append_manage_data_op(
        data_name="orbitsplit:receipt", data_value=bytes.fromhex(digest)
    )
    tx = builder.set_timeout(180).build()
    tx.sign(payer)
    result = _submit_via_rpc(tx)
    return {"hash": result["hash"], "ledger": result.get("ledger"),
            "receipt_hash": digest, "successful": result.get("successful")}


def _rpc(method: str, params: dict) -> dict:
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method,
                       "params": params}).encode()
    req = urllib.request.Request(
        RPC_TESTNET, data=body,
        headers={"Content-Type": "application/json", **_UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.loads(resp.read().decode())
    if "error" in payload:
        raise RuntimeError(f"RPC {method} error: {payload['error']}")
    return payload["result"]


def _submit_via_rpc(tx) -> dict:
    """Submit via Stellar RPC sendTransaction and poll until final.

    RPC submission works for classic transactions too and avoids a
    Horizon POST round-trip; verification still goes through Horizon.
    """
    sent = _rpc("sendTransaction", {"transaction": tx.to_xdr()})
    if sent.get("status") not in ("PENDING", "DUPLICATE"):
        raise RuntimeError(f"sendTransaction rejected: {sent}")
    tx_hash = sent["hash"]
    for _ in range(30):
        time.sleep(2)
        got = _rpc("getTransaction", {"hash": tx_hash})
        if got.get("status") == "SUCCESS":
            return {"hash": tx_hash, "ledger": got.get("ledger"),
                    "successful": True}
        if got.get("status") == "FAILED":
            raise RuntimeError(f"transaction failed on-chain: {got}")
    raise TimeoutError(f"transaction {tx_hash} not final after 60s")


def verify_transaction(tx_hash: str, horizon_url: str = HORIZON_TESTNET) -> dict:
    """Fetch a tx and its payment operations from Horizon and summarise."""
    def get(path: str) -> dict:
        req = urllib.request.Request(
            f"{horizon_url}{path}",
            headers={"Accept": "application/json", **_UA})
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())

    tx = get(f"/transactions/{tx_hash}")
    ops = get(f"/transactions/{tx_hash}/operations?limit=100")
    payments = [
        {"from": op.get("from"), "to": op.get("to"),
         "amount": op.get("amount"), "asset_type": op.get("asset_type")}
        for op in ops["_embedded"]["records"] if op["type"] == "payment"
    ]
    data_ops = [
        {"name": op.get("name"), "value": op.get("value")}
        for op in ops["_embedded"]["records"] if op["type"] == "manage_data"
    ]
    total_stroops = sum(
        int(round(float(p["amount"]) * 10_000_000)) for p in payments)
    return {
        "hash": tx["hash"], "ledger": tx["ledger"],
        "successful": tx["successful"], "memo": tx.get("memo"),
        "payments": payments, "manage_data": data_ops,
        "total_paid_xlm": stroops_to_xlm(total_stroops),
        "explorer": f"https://stellar.expert/explorer/testnet/tx/{tx['hash']}",
    }
