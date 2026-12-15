import unittest

from stellar_sdk import Keypair

from orbitsplit.core import (
    Recipient, plan_split, receipt_hash, stroops_to_xlm, xlm_to_stroops,
)


def addr() -> str:
    return Keypair.random().public_key


class TestAmounts(unittest.TestCase):
    def test_roundtrip(self):
        self.assertEqual(xlm_to_stroops("12.5"), 125_000_000)
        self.assertEqual(xlm_to_stroops("0.0000001"), 1)
        self.assertEqual(stroops_to_xlm(125_000_000), "12.5")
        self.assertEqual(stroops_to_xlm(1), "0.0000001")

    def test_rejects_dust_and_nonpositive(self):
        for bad in ["0", "-1", "0.00000001", "abc"]:
            with self.assertRaises(ValueError):
                xlm_to_stroops(bad)


class TestSplit(unittest.TestCase):
    def test_exact_sum_awkward_weights(self):
        rs = [Recipient("a", addr(), 1), Recipient("b", addr(), 1),
              Recipient("c", addr(), 1)]
        payouts = plan_split("10", rs)  # 10 XLM / 3 is not exact in stroops
        self.assertEqual(sum(p.stroops for p in payouts), xlm_to_stroops("10"))
        # deterministic: first recipient gets the extra stroop
        self.assertEqual(payouts[0].stroops, payouts[1].stroops + 1)
        self.assertEqual(payouts[1].stroops, payouts[2].stroops)

    def test_weighted(self):
        rs = [Recipient("creator", addr(), 50), Recipient("editor", addr(), 30),
              Recipient("fund", addr(), 20)]
        payouts = plan_split("12.5", rs)
        self.assertEqual([p.xlm for p in payouts], ["6.25", "3.75", "2.5"])

    def test_rejects_bad_inputs(self):
        with self.assertRaises(ValueError):
            plan_split("1", [])
        with self.assertRaises(ValueError):
            plan_split("1", [Recipient("x", "GINVALID", 1)])
        a = addr()
        with self.assertRaises(ValueError):
            plan_split("1", [Recipient("x", a, 1), Recipient("y", a, 1)])
        with self.assertRaises(ValueError):
            plan_split("1", [Recipient("x", addr(), 0)])

    def test_receipt_hash_stable_and_sensitive(self):
        rs = [Recipient("a", addr(), 1), Recipient("b", addr(), 3)]
        p1 = plan_split("4", rs)
        self.assertEqual(receipt_hash("4", p1), receipt_hash("4", p1))
        self.assertNotEqual(receipt_hash("4", p1), receipt_hash("4", p1, "other"))


if __name__ == "__main__":
    unittest.main()
