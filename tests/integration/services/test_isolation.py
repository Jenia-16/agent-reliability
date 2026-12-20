"""Exercise actual Session commits and failures without committing fixture rows."""

import pytest
from sqlalchemy import Connection, select, update
from sqlalchemy.orm import Session, sessionmaker

from agent_reliability.migration_target import isolated_connection
from agent_reliability.models import Base, Customer
from agent_reliability.seed.definitions import uid

pytestmark = pytest.mark.integration


def test_savepoint_containment(
    db: Connection, service_sessions: sessionmaker[Session]
) -> None:
    outer = db.get_transaction()
    customer = Customer.customer_id == uid("C02")
    tier = select(Customer.membership_tier).where(customer)
    assert db.scalar(tier) == "silver"
    with service_sessions() as session:
        session.execute(update(Customer).where(customer).values(membership_tier="gold"))
        assert db.in_nested_transaction()
        session.commit()
    assert db.scalar(tier) == "gold"
    with (
        pytest.raises(RuntimeError, match="injected"),
        service_sessions.begin() as session,
    ):
        session.execute(
            update(Customer).where(customer).values(membership_tier="standard")
        )
        raise RuntimeError("injected")
    assert db.scalar(tier) == "gold"
    assert db.get_transaction() is outer and outer.is_active
    with isolated_connection() as observer:
        assert (
            observer.exec_driver_sql("SELECT pg_backend_pid()").scalar_one()
            != db.exec_driver_sql("SELECT pg_backend_pid()").scalar_one()
        )
        assert observer.scalar(tier) is None
        for table in Base.metadata.sorted_tables:
            assert observer.execute(table.select().limit(1)).first() is None
