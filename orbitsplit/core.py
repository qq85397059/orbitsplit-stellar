"""OrbitSplit core: exact split math and receipt hashing (no network)."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

STROOPS_PER_XLM = 10_000_000


def xlm_to_stroops(amount: str) -> int:
    """Parse an XLM decimal string into integer stroops, rejecting dust."""
    try:
        value = Decimal(amount)
    except (InvalidOperation, TypeError) as exc:
        raise ValueError(f"invalid amount: {amount!r}") from exc
    if value <= 0:
        raise ValueError("amount must be positive")
    stroops = value * STROOPS_PER_XLM
    if stroops != stroops.to_integral_value():
        raise ValueError("amount has more than 7 decimal places (below 1 stroop)")
    return int(stroops)


def stroops_to_xlm(stroops: int) -> str:
    whole, frac = divmod(stroops, STROOPS_PER_XLM)
    return f"{whole}.{frac:07d}".rstrip("0").rstrip(".") or "0"


@dataclass(frozen=True)
class Recipient:
    label: str
    address: str
    weight: int  # relative weight, e.g. 50 means 50 shares


@dataclass(frozen=True)
class Payout:
    label: str
    address: str
    weight: int
    stroops: int

    @property
    def xlm(self) -> str:
        return stroops_to_xlm(self.stroops)


def validate_address(address: str) -> bool:
    """Validate a Stellar ed25519 public key (G...) including checksum."""
    try:
        from stellar_sdk import StrKey
    except ImportError:  # pragma: no cover - sdk is a declared dependency
        return address.startswith("G") and len(address) == 56
    return bool(StrKey.is_valid_ed25519_public_key(address))


def plan_split(total_xlm: str, recipients: list[Recipient]) -> list[Payout]:
    """Split `total_xlm` by weight using largest-remainder rounding.

    Guarantees sum(payouts) == total exactly, in stroops, with a
    deterministic tie-break (earlier recipient wins the extra stroop).
    """
    if not recipients:
        raise ValueError("at least one recipient is required")
    seen: set[str] = set()
    for r in recipients:
        if r.weight <= 0:
            raise ValueError(f"weight for {r.label!r} must be positive")
        if not validate_address(r.address):
            raise ValueError(f"invalid Stellar address for {r.label!r}: {r.address}")
        if r.address in seen:
            raise ValueError(f"duplicate recipient address: {r.address}")
        seen.add(r.address)

    total = xlm_to_stroops(total_xlm)
    weight_sum = sum(r.weight for r in recipients)
    if total < len(recipients):
        raise ValueError("total is too small to give every recipient >= 1 stroop")

    floors, remainders = [], []
    for r in recipients:
        exact_num = total * r.weight
        floors.append(exact_num // weight_sum)
        remainders.append(exact_num % weight_sum)
    leftover = total - sum(floors)
    order = sorted(range(len(recipients)), key=lambda i: (-remainders[i], i))
    for i in order[:leftover]:
        floors[i] += 1
    if any(f <= 0 for f in floors):
        raise ValueError("a recipient would receive 0 stroops; increase total or rebalance weights")
    return [
        Payout(r.label, r.address, r.weight, floors[i])
        for i, r in enumerate(recipients)
    ]


def receipt_hash(total_xlm: str, payouts: list[Payout], note: str = "") -> str:
    """SHA-256 of the canonical split plan; stored on-chain via manage_data."""
    canonical = {
        "app": "orbitsplit/1",
        "total_stroops": xlm_to_stroops(total_xlm),
        "note": note,
        "payouts": [
            {"label": p.label, "address": p.address, "stroops": p.stroops}
            for p in payouts
        ],
    }
    blob = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(blob).hexdigest()
