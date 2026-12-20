"""Compare metadata with the approved ERD without a database."""

import re
from pathlib import Path

from sqlalchemy import DateTime, Numeric, Uuid
from sqlalchemy.orm import configure_mappers

from agent_reliability.models import Base


def test_documented_schema() -> None:
    configure_mappers()
    diagram = (
        (Path(__file__).parents[1] / "docs/database-schema.md")
        .read_text(encoding="utf8")
        .split("erDiagram")[1]
        .split("```")[0]
    )
    entities = dict(
        re.findall(r"^    (\w+) \{\n(.*?)^    \}", diagram, re.MULTILINE | re.DOTALL)
    )
    assert len(entities) == len(Base.registry.mappers) == 9
    assert set(entities) == set(Base.metadata.tables)
    assert sum(len(t.c) for t in Base.metadata.tables.values()) == 111
    for name, fields in entities.items():
        table = Base.metadata.tables[name]
        assert [line.split()[1] for line in fields.splitlines()] == list(table.c.keys())
        for line in fields.splitlines():
            kind, key, *_ = line.split()
            col = table.c[key]
            assert col.nullable == ("nullable" in line)
            assert col.primary_key == (" PK" in line)
            if col.primary_key:
                assert str(col.server_default.arg) == "gen_random_uuid()"
            if kind == "uuid":
                assert isinstance(col.type, Uuid)
            elif kind == "money_inr":
                assert isinstance(col.type, Numeric) and (
                    col.type.precision,
                    col.type.scale,
                    col.type.asdecimal,
                ) == (12, 2, True)
            elif kind == "timestamptz":
                assert isinstance(col.type, DateTime) and col.type.timezone
            else:
                assert str(col.type).lower() == kind
        assert all(c.name for c in table.constraints | table.indexes)
        assert all(f.ondelete == "RESTRICT" for f in table.foreign_key_constraints)
    assert sum(len(t.indexes) for t in Base.metadata.tables.values()) == 7
