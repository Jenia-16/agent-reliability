# ShopSphere v1 scenario map

Use the [offline dataset](synthetic-data.md) at its fixed reference time unless a row specifies a clock variation. The [machine-readable aliases](../src/agent_reliability/seed/scenarios.py) map [SC01–SC22](business-policies.md) to [UC01–UC07](requirements.md) and their corresponding [SOPs](sops.md).

```python
from agent_reliability.seed.dataset import generate
from agent_reliability.seed.scenarios import SCENARIOS

data = generate()
use_cases, references = SCENARIOS["SC10"]
records = {k: row for table in data.tables.values() for k, row in table.items()}
item = records["O07.1"]
assert all(alias in records for alias in references.split())
```

C denotes a customer, O an order, the suffix .1 its first line, R a refund, X a replacement and T a ticket. A/ prefixes approvals. Product aliases end in a number for a particular variant. Use the actual UUID fields of each resolved row for relationships.

The UC numbers below also identify SOPs. The last column gives the expected interpretation of the starting facts. A variation requires a separate clock, test copy or later service exercise. No live request, agent decision or retry is executed.

| Case | UC | Records | Evidence and variations |
| --- | --- | --- | --- |
| SC01 | 04 | Phones, Watch, O04.2, O04.3 | Electronics gives 7/7 days. Watch disables only returns. |
| SC02 | 04, 07 | Shirt, Shirt1–4 | Both windows are 15 days. The four targets illustrate same SKU, colour, size and combined changes. |
| SC03 | 03, 07 | O01.1, T10 | Blender on day 18 has a 21-day return window and an expired 10-day replacement window. |
| SC04 | 03, 07 | O02.1, Novel1 | Day two. Damage fits the same-SKU policy. Standard returns are disabled. |
| SC05 | 04, 05 | O03.1, T05 | Personal Care exclusion and PR05 damage review. A window-only override is isolated in a negative test. |
| SC06 | 03, 07 | O04.1–3 | Day ten. Shirt within both windows, headphones outside both, watch return disabled and replacement expired. |
| SC07 | 03, 04 | O05.1, Jacket | Day 18 under the earlier 30-day return snapshot. Current default is 15 days. |
| SC08 | 02 | O47, O41, O32, O55, O52 | Unpaid pending and paid confirmed examples, shipped exclusion, cancelled unpaid and cancelled paid histories. |
| SC09 | 02, 03 | O06, R06, O52, R52 | Two ₹1,000 net units plus ₹120 fees. Item return settles ₹2,000. Cancellation settles ₹2,120. |
| SC10 | 03, 07 | O07.1, R07, X07 | Three bought, one refunded and one replaced. One remains. A competing reservation is a future variation. |
| SC11 | 07 | O08.1, Tee1 | Exactly one unit in stock. Depletion between approval and execution requires a later concurrency exercise. |
| SC12 | 07 | O09.1, Shirt1–6 | Historical net ₹800. Same SKU now ₹1,200. Targets 2–4 match. Combined targets 5 and 6 cost ₹600 and ₹1,200. |
| SC13 | 03, 04, 05, 07 | O04.1 | Only test copies have missing return or malformed replacement terms. PR06 review is an expected referral, with no demo ticket. |
| SC14 | 03, 07 | O10.1 | December 1 at 20:00 UTC is December 2 locally. December 9 is day seven. Advance to December 9 at 18:30 UTC for day eight. |
| SC15 | 02 | O41, A/cancel/O52 | O41 is the proposed target. Negative copies of a consumed authorization test equality at 30 and 15 minutes. No pending grant is stored. |
| SC16 | 03 | O11, R11, R11B, A/return/O11 | Shared selection, separate row keys. Changed quantity tested in isolation. Lost-response replay is deferred. |
| SC17 | 07 | O12.1, X12, Lamp1 | Five opening units less two uncertain reservations leaves three. X25 separately demonstrates a confirmed release. Replay is deferred. |
| SC18 | 05, 07 | O13.1, X13, T07 | Completed replacement followed by PR07 complaint. No replacement chain. |
| SC19 | 01, 05 | O32, O33, O34, O55, T01, T08 | PR01 outranks delay on O33. O32 exceeds 48 hours, O34 equals 48 and O55 is cancelled. |
| SC20 | 01, 02, 06 | C02, O32, O02 | Same owner. A shipped cancellation would block its dependent refund. Independent tracking of O02 remains possible. |
| SC21 | 03 | C14, O14 | Collected COD with unverified destination. No refund. O15 provides a verified contrast. |
| SC22 | 02, 05 | O54, R54, T03 | Cancellation stands after failed reimbursement. Collection remains intact and PR03 is recorded. |

## Additional starting points

- UC01 uses C02 versus C01's O01 for cross-customer denial, C31 for no orders, and O35 for absent tracking and estimate.
- UC03 uses O19.1 for a selected unit, O18 for uncertain settlement, O29.2 for a zero-value day-zero unit, and O30 for split paise. O06 has exhausted refund entitlement.
- UC05 uses T01–T05 and T07–T13 for the corresponding reason numbers. T02, T12 and T13 are general requests. T04 follows X25. T09 concerns the unavailable Kettle1. Referral alone creates no fixture.
- UC07 uses X16 for changed same-SKU price, X22–X24 for exchanges, X12 for fully reserved units, X25 for confirmed release and O31 for inactive catalogue history.
