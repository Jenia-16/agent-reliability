"""Offline checks for the approved ShopSphere demonstration."""

import subprocess
import sys
from decimal import Decimal
from uuid import UUID

from agent_reliability.seed.dataset import fingerprint, generate
from agent_reliability.seed.validation import validate


def test_offline_command_in_fresh_process():
    result = subprocess.run(
        [sys.executable, "-m", "agent_reliability.seed", "validate"],
        check=True,
        text=True,
        capture_output=True,
    )
    assert "shopsphere-demo-v1 2026-12-09T12:00:00+00:00" in result.stdout
    digest = "37dc8ff32c3e7121056ac10fb0486d32941d2e0e35e02912a4b0d6b142f87638"
    assert result.stdout.splitlines()[-1] == f"SHA-256 {digest}"
    assert fingerprint(generate()) == digest


def test_reproducible():
    data = generate()
    validate(data)
    assert fingerprint(data) == fingerprint(generate())
    assert {k: len(v) for k, v in data.tables.items()} == {
        "customers": 35,
        "products": 35,
        "product_variants": 72,
        "orders": 56,
        "order_items": 124,
        "refunds": 14,
        "replacements": 10,
        "support_tickets": 12,
        "action_approvals": 30,
    }
    for table in data.tables.values():
        for row in table.values():
            assert all(v.version == 5 for v in row.values() if isinstance(v, UUID))
    assert all(
        a["status"] == "consumed" for a in data.tables["action_approvals"].values()
    )


def test_fees_and_snapshots():
    t = generate().tables
    for key in ("O06", "O52"):
        assert t["orders"][key]["amount_paid"] == Decimal("2120.00")
    assert t["refunds"]["R06"]["refund_amount"] == 2000
    assert t["refunds"]["R52"]["refund_amount"] == 2120
    assert t["order_items"]["O05.1"]["return_policy_snapshot"]["window_days"] == 30
    assert "unit_net_amount" not in t["order_items"]["O06.1"]
