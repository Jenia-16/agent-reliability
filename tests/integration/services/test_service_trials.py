"""Opt-in disposable service races. Never use this module to adopt existing rows."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from decimal import Decimal
from threading import Barrier, Lock
from uuid import uuid4

import pytest
from sqlalchemy import Connection, event, literal_column, select
from sqlalchemy.orm import sessionmaker

from agent_reliability.migration_target import (
    guard_business_tables,
    isolated_connection,
    require_empty_test,
    verify_test,
)
from agent_reliability.models import Base, ProductVariant, Refund
from agent_reliability.seed import loader
from agent_reliability.seed.dataset import generate
from agent_reliability.seed.definitions import AS_OF, uid
from agent_reliability.seed.validation import validate
from agent_reliability.services import (
    BusinessError,
    CancellationService,
    CustomerContext,
    ErrorCode,
    FixedClock,
    ProcessingService,
    Referral,
    RefundService,
    ReplacementService,
    Selection,
    TicketService,
)
from agent_reliability.services.accounting import payment_balance

pytestmark = pytest.mark.integration
CLOCK = FixedClock(AS_OF)
TABLES = Base.metadata.sorted_tables


def identity(db: Connection) -> tuple:
    return tuple(
        db.exec_driver_sql(
            "SELECT system_identifier::text,oid FROM pg_control_system() CROSS JOIN pg_database WHERE datname=current_database()"
        ).one()
    )


def xid(db: Connection) -> str:
    return str(
        int(db.exec_driver_sql("SELECT pg_current_xact_id()::text").scalar_one())
        % 2**32
    )


def ensure(ok: bool) -> None:
    if not ok:
        raise loader.Conflict("Service trial identity, contents or row origin mismatch")


class Trial:
    """One in-memory manifest. No cleanup path accepts a previous run's data."""

    order_keys = ("O08", "O09", "O30", "O41")

    def __init__(self, db: Connection):
        data = generate()
        validate(data)
        loader._guard(db, data, write=True)
        require_empty_test(db)
        self.origin = identity(db)
        self.lock = Lock()
        self.rows = {table.name: {} for table in TABLES}
        orders = [data.tables["orders"][key] for key in self.order_keys]
        order_ids = {o["order_id"] for o in orders}
        items = [
            i for i in data.tables["order_items"].values() if i["order_id"] in order_ids
        ]
        # This subset deliberately starts without refunds, replacements or approvals.
        # Reconcile the projected state before any inserts. A paid status alone
        # cannot reveal an omitted reservation or a prior failed attempt.
        for order in orders:
            balance = payment_balance(
                order["total_amount"],
                order["amount_paid"],
                (),
                collection_failed=order["payment_status"] == "failed",
            )
            if balance.payment_status != order["payment_status"]:
                raise loader.Conflict("Incomplete trial payment history")
        item_ids = {i["order_item_id"] for i in items}
        if (
            any(r["order_id"] in order_ids for r in data.tables["refunds"].values())
            or any(
                r["order_item_id"] in item_ids
                for r in data.tables["replacements"].values()
            )
            or any(o["cancellation_approval_id"] is not None for o in orders)
        ):
            raise loader.Conflict("Omitted trial remedy history")
        variants = [
            v
            for v in data.tables["product_variants"].values()
            if v["variant_id"] in {uid("Shirt3"), *(i["variant_id"] for i in items)}
        ]
        subset = {
            "orders": orders,
            "order_items": items,
            "product_variants": variants,
            "products": [
                p
                for p in data.tables["products"].values()
                if p["product_id"] in {v["product_id"] for v in variants}
            ],
            "customers": [
                c
                for c in data.tables["customers"].values()
                if c["customer_id"] in {o["customer_id"] for o in orders}
            ],
        }
        version = xid(db)
        for table in TABLES:
            for row in subset.get(table.name, []):
                db.execute(table.insert(), row)
                pk = next(iter(table.primary_key.columns)).name
                self.rows[table.name][row[pk]] = (
                    version,
                    loader.expected_row(table.name, row),
                )
        self.compare(db)

    def compare(self, db: Connection) -> None:
        ensure(identity(db) == self.origin)
        for table in TABLES:
            pk = next(iter(table.primary_key.columns)).name
            unseen = self.rows[table.name].copy()
            for actual in db.execute(
                select(table, literal_column("xmin::text").label("origin_xid"))
            ).mappings():
                ensure(actual[pk] in unseen)
                version, expected = unseen.pop(actual[pk])
                ensure(version == actual["origin_xid"])
                ensure(
                    all(
                        loader.same_value(expected[c.name], actual[c.name])
                        for c in table.columns
                    )
                )
            ensure(not unseen)

    def remove(self, db: Connection) -> None:
        """Compare every value and transaction origin under writer locks first."""
        loader._guard(db, generate(), write=True)
        self.compare(db)
        for table in reversed(TABLES):
            ids = list(self.rows[table.name])
            if ids:
                pk = next(iter(table.primary_key.columns))
                ensure(
                    db.execute(table.delete().where(pk.in_(ids))).rowcount == len(ids)
                )
        require_empty_test(db)

    def factory(self, db: Connection):
        ensure(not db.in_transaction())
        sessions = sessionmaker(bind=db)

        @event.listens_for(sessions, "after_begin")
        def preflight(session, transaction, connection):
            verify_test(connection, self.origin[0])
            ensure(identity(connection) == self.origin)
            guard_business_tables(connection, write=False)

        @event.listens_for(sessions, "after_flush")
        def record(session, context):
            # Top-level service transactions only. Unexpected aborts fail comparison.
            version = xid(session.connection())
            with self.lock:
                ensure(not session.deleted)
                for obj in [*session.new, *session.dirty]:
                    table = obj.__table__
                    pk = getattr(obj, next(iter(table.primary_key.columns)).name)
                    manifest = self.rows[table.name]
                    ensure((pk in manifest) == (obj in session.dirty))
                    manifest[pk] = (
                        version,
                        {c.name: deepcopy(getattr(obj, c.name)) for c in table.columns},
                    )

        return sessions


@pytest.mark.parametrize(
    "key,reason",
    [
        ("O11", "Incomplete trial payment history"),
        ("O18", "Omitted trial remedy history"),
        ("O12", "Omitted trial remedy history"),
    ],
)
def test_incomplete_history_refused_before_insert(db, monkeypatch, key, reason):
    monkeypatch.setattr(Trial, "order_keys", (key,))
    with pytest.raises(loader.Conflict, match=reason):
        Trial(db)
    require_empty_test(db)


def test_manifest_refusal_and_rollback(db):
    trial = Trial(db)
    key = uid("Tee1")
    original = trial.rows["product_variants"][key]
    trial.rows["product_variants"][key] = ("0", original[1])
    with pytest.raises(loader.Conflict):
        trial.remove(db)
    trial.rows["product_variants"][key] = original
    for mutation in ("changed", "missing", "extra"):
        nested = db.begin_nested()
        try:
            table = ProductVariant.__table__
            if mutation == "changed":
                db.execute(
                    table.update()
                    .where(table.c.variant_id == key)
                    .values(stock_quantity=0)
                )
            elif mutation == "missing":
                # Simulate a row missing from the observed set with a manifest-only key.
                trial.rows["product_variants"][uuid4()] = original
            else:
                db.execute(
                    Base.metadata.tables["customers"]
                    .insert()
                    .values(
                        name="Extra",
                        email="extra@example.invalid",
                        membership_tier="standard",
                    )
                )
            with pytest.raises(loader.Conflict):
                trial.remove(db)
        finally:
            nested.rollback()
            if mutation == "missing":
                trial.rows["product_variants"].popitem()
    trial.remove(db)


def race(first, second):
    barrier = Barrier(2, timeout=10)

    def worker(action):
        barrier.wait()
        try:
            return action()
        except BusinessError as exc:
            return exc.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(worker, (first, second)))


def exercise(left, right, run=race):
    """Two independent backends. Check both winners and rejected contenders."""
    owner = CustomerContext(uid("C11"))
    a, b = [CancellationService(f, CLOCK) for f in (left, right)]
    grant = a.grant_approval(
        owner, a.request_cancellation(owner, uuid4(), "SS-26-10041")
    )
    x, y = run(
        lambda: a.cancel_order(owner, grant), lambda: b.cancel_order(owner, grant)
    )
    assert x == y and x.refund.amount > 0

    owner = CustomerContext(uid("C09"))
    r = RefundService(left, CLOCK)
    s = ReplacementService(right, CLOCK)
    item = Selection(uid("O09.1"), 1, "damaged")
    refund = r.grant_approval(
        owner, r.request_refund(owner, uuid4(), "SS-26-10009", (item,))
    )
    replacement = s.grant_approval(
        owner, s.request_replacement(owner, uuid4(), item, uid("Shirt3"))
    )
    pair = run(
        lambda: r.initiate_refund(owner, refund),
        lambda: s.initiate_replacement(owner, replacement),
    )
    assert pair.count(ErrorCode.INELIGIBLE) == 1
    assert sorted(
        r.get_approval(owner, token.operation_id).status
        for token in (refund, replacement)
    ) == ["approved", "consumed"]

    owner = CustomerContext(uid("C08"))
    a, b = [ReplacementService(f, CLOCK) for f in (left, right)]
    target = uid("Tee1")
    grants = [
        a.grant_approval(
            owner,
            a.request_replacement(
                owner, uuid4(), Selection(uid(key), 1, "damaged"), target
            ),
        )
        for key in ("O08.1", "O08.2")
    ]
    pair = run(
        lambda: a.initiate_replacement(owner, grants[0]),
        lambda: b.initiate_replacement(owner, grants[1]),
    )
    assert pair.count(ErrorCode.INELIGIBLE) == 1
    winner = next(v for v in pair if v != ErrorCode.INELIGIBLE)
    stock = select(ProductVariant.stock_quantity).where(
        ProductVariant.variant_id == target
    )
    with left.begin() as session:
        assert session.scalar(stock) == 0

    def fail(factory):
        return ProcessingService(factory, CLOCK).advance_replacement(
            owner, winner.replacement_id, "confirmed_failure"
        )

    x, y = run(lambda: fail(left), lambda: fail(right))
    assert x == y and x.status == "failed"
    with right.begin() as session:
        assert session.scalar(stock) == 1

    a, b = [TicketService(f, CLOCK) for f in (left, right)]
    op = uuid4()
    ref = Referral("Connect me to support")
    direct = a.explicit_help(owner, op, ref)
    pair = run(
        lambda: a.create_support_ticket(owner, ref, direct),
        lambda: b.request_ticket(owner, op, ref),
    )
    assert pair.count(ErrorCode.CONFLICT) == 1
    assert not any(isinstance(v, ErrorCode) and v != ErrorCode.CONFLICT for v in pair)


def test_sequential_rehearsal(db):
    """Check scenario data under outer rollback without starting any worker."""
    Trial(db)
    outer = db.get_transaction()
    sessions = sessionmaker(bind=db, join_transaction_mode="create_savepoint")

    def sequential(first, second):
        results = []
        for action in (first, second):
            try:
                results.append(action())
            except BusinessError as exc:
                results.append(exc.code)
        return results

    exercise(sessions, sessions, sequential)
    owner, service, grant = prepare_group(sessions)
    group = service.initiate_refund(owner, grant)
    assert verify_group(sessions, owner, grant) == group
    assert not db.in_nested_transaction()
    assert outer.is_active and db.get_transaction() is outer


GROUP_AMOUNTS = {uid("O30.1"): Decimal("933.34"), uid("O30.2"): Decimal("933.32")}


def prepare_group(sessions):
    """Use the same owned purchase, eligibility checks and grant on both paths."""
    owner = CustomerContext(uid("C30"))
    service = RefundService(sessions, CLOCK)
    reference = "SS-26-10030"
    order = service.get_order(owner, reference)
    assert order.summary.order_status == "delivered"
    assert order.payment_status == "paid" and order.summary.total_amount == Decimal(
        "2809.00"
    )
    assert {i.order_item_id: i.quantity for i in order.items} == {
        uid("O30.1"): 2,
        uid("O30.2"): 1,
    }
    lines = tuple(Selection(item, 1, "damaged") for item in GROUP_AMOUNTS)
    decisions = service.check_refund_eligibility(owner, reference, lines)
    assert all(d.decision.eligible and d.remaining >= 1 for d in decisions)
    assert {d.item_id: d.decision.amount for d in decisions} == GROUP_AMOUNTS
    pending = service.request_refund(owner, uuid4(), reference, lines)
    grant = service.grant_approval(owner, pending)
    assert grant.status == "approved"
    return owner, service, grant


def verify_group(sessions, owner, grant):
    """Read both persisted rows and reject any replay that tries to flush."""
    with sessions.begin() as session:
        rows = session.scalars(
            select(Refund).where(Refund.operation_id == grant.operation_id)
        ).all()
        assert len(rows) == len({r.idempotency_key for r in rows}) == 2
        assert all(
            r.approval_id == grant.approval_id
            and r.quantity == 1
            and r.status == "initiated"
            and r.refund_destination_type == "original_source"
            for r in rows
        )
        assert {r.order_item_id: r.refund_amount for r in rows} == GROUP_AMOUNTS
        ids = {r.refund_id for r in rows}

    def reject_flush(*args):
        raise AssertionError("Replay attempted a write")

    event.listen(sessions, "before_flush", reject_flush)
    try:
        service = RefundService(sessions, CLOCK)
        assert service.get_approval(owner, grant.operation_id).status == "consumed"
        replay = service.initiate_refund(owner, grant)
        assert {r.refund_id for r in replay} == ids
        return replay
    finally:
        event.remove(sessions, "before_flush", reject_flush)


def lost_ack(trial, db, monkeypatch):
    """Throw after real driver commit and inspect the group on a fresh backend."""
    owner, service, grant = prepare_group(trial.factory(db))
    real_commit = db.dialect.do_commit

    def lose(raw):
        real_commit(raw)
        raise OSError("simulated missing acknowledgement")

    with monkeypatch.context() as patch:
        patch.setattr(db.dialect, "do_commit", lose)
        with pytest.raises(BusinessError, match="COMMIT_OUTCOME_UNKNOWN"):
            service.initiate_refund(owner, grant)
    with isolated_connection() as fresh:
        verify_group(trial.factory(fresh), owner, grant)


def test_committed_service_races(migrated, pytestconfig, monkeypatch):
    if not pytestconfig.getoption("--committed-services"):
        pytest.skip("requires separate committed service authorization")
    ensure(
        pytestconfig.getoption("--postgres")
        and not pytestconfig.getoption("--committed-seed")
    )
    with isolated_connection() as setup, setup.begin():
        trial = Trial(setup)
    try:
        with isolated_connection() as a, isolated_connection() as b:
            with a.begin(), b.begin():
                ensure(
                    a.exec_driver_sql("SELECT pg_backend_pid()").scalar_one()
                    != b.exec_driver_sql("SELECT pg_backend_pid()").scalar_one()
                )
            exercise(trial.factory(a), trial.factory(b))
        with isolated_connection() as db:
            lost_ack(trial, db, monkeypatch)
    finally:
        with isolated_connection() as cleanup, cleanup.begin():
            trial.remove(cleanup)
    with isolated_connection() as final, final.begin():
        require_empty_test(final)
