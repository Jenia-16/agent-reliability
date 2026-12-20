"""Independent purchase terms, strict snapshots and local calendar boundaries."""

from datetime import UTC, datetime, timedelta

import pytest

from agent_reliability.services import FixedClock
from agent_reliability.services.policies import (
    check_terms,
    read_snapshot,
    resolve_policy,
)

DELIVERY = datetime(2026, 12, 1, 20, tzinfo=UTC)
RETURN = {
    "schema_version": 1,
    "policy_version": "auralink-v1",
    "allowed": True,
    "window_days": 7,
    "allowed_reasons": ["damaged"],
}
REPLACE = dict(RETURN, allowed_types=["same_product"])


@pytest.mark.parametrize(
    "category,days",
    [
        ("Electronics", (7, 7)),
        ("Clothing", (15, 15)),
        ("Home and Kitchen", (10, 10)),
        ("Books", (None, 7)),
        ("Personal Care", (None, None)),
    ],
)
def test_independent_defaults(category, days):
    assert (
        tuple(
            resolve_policy(category, kind).window_days
            for kind in ("return", "replacement")
        )
        == days
    )


def test_replace_lists_and_enable_only_with_complete_terms():
    terms = resolve_policy(
        "Home and Kitchen",
        "return",
        {"window_days": 21, "allowed_reasons": ["defective"]},
    )
    assert terms.allowed_reasons == ("defective",)
    assert terms.window_days == 21
    assert resolve_policy("Home and Kitchen", "replacement").window_days == 10
    assert resolve_policy(
        "Books",
        "return",
        {"allowed": True, "window_days": 7, "allowed_reasons": ["damaged"]},
    ).allowed
    assert not resolve_policy(
        "Electronics",
        "return",
        {"allowed": False, "window_days": None, "allowed_reasons": []},
    ).allowed


@pytest.mark.parametrize(
    "category,kind,override",
    [
        ("Books", "return", {"window_days": 5}),
        ("Books", "return", {"allowed": True}),
        ("Books", "return", {"schema_version": 1}),
        ("Clothing", "replacement", {"allowed_types": ["same_product"]}),
        ("Books", "replacement", {"allowed_types": ["colour_exchange"]}),
        ("Electronics", "return", {"allowed_reasons": ["size_issue"]}),
        ("Electronics", "return", {"window_days": True}),
        ("Electronics", "return", {"policy_version": "x"}),
        ("Unknown", "return", {}),
    ],
)
def test_invalid_overrides(category, kind, override):
    with pytest.raises(ValueError):
        resolve_policy(category, kind, override)


@pytest.mark.parametrize(
    "bad",
    [
        None,
        [],
        {},
        REPLACE,
        dict(RETURN, unexpected=1),
        dict(RETURN, schema_version=True),
        dict(RETURN, schema_version=2),
        dict(RETURN, policy_version="unknown-v1"),
        dict(RETURN, policy_version=""),
        dict(RETURN, allowed=1),
        dict(RETURN, window_days=True),
        dict(RETURN, window_days=0),
        dict(RETURN, allowed=False),
        dict(RETURN, allowed_reasons=["damaged", "damaged"]),
        dict(RETURN, allowed_reasons=[{}]),
        dict(RETURN, allowed_reasons=("damaged",)),
        dict(RETURN, allowed_reasons=["unknown"]),
    ],
)
def test_corrupt_return_blocks_only_return(bad):
    clock = FixedClock(DELIVERY)
    decision = check_terms("return", bad, DELIVERY, "damaged", clock)
    assert not decision.eligible and decision.review_code == "PR06"
    assert check_terms(
        "replacement",
        REPLACE,
        DELIVERY,
        "damaged",
        clock,
        replacement_type="same_product",
    ).eligible


@pytest.mark.parametrize(
    "bad",
    [
        RETURN,
        dict(REPLACE, allowed_types=[]),
        dict(REPLACE, allowed_types=["same_product"] * 2),
        dict(REPLACE, allowed_reasons=["size_issue"]),
        dict(REPLACE, allowed_reasons=["change_of_mind"]),
        dict(
            REPLACE,
            allowed_types=["size_exchange", "colour_exchange"],
            allowed_reasons=["size_issue"],
        ),
    ],
)
def test_incompatible_historical_terms(bad):
    with pytest.raises(ValueError):
        read_snapshot("replacement", bad)
    clock = FixedClock(DELIVERY)
    result = check_terms(
        "replacement", bad, DELIVERY, "damaged", clock, replacement_type="same_product"
    )
    assert result.review_code == "PR06"
    assert check_terms("return", RETURN, DELIVERY, "damaged", clock).eligible


def test_unusable_preference_pair_with_otherwise_valid_codes():
    snapshot = dict(
        REPLACE,
        policy_version="harbor-v1",
        allowed_types=["size_exchange", "colour_exchange"],
        allowed_reasons=["size_issue"],
    )
    with pytest.raises(ValueError, match="Unusable replacement type"):
        read_snapshot("replacement", snapshot)


def test_replacement_override_replaces_lists_without_mutating_defaults():
    override = {"allowed_reasons": ["size_issue"], "allowed_types": ["size_exchange"]}
    terms = resolve_policy("Clothing", "replacement", override)
    override["allowed_types"].clear()
    assert terms.allowed_types == ("size_exchange",)
    assert len(resolve_policy("Clothing", "replacement").allowed_types) == 4
    assert "change_of_mind" in resolve_policy("Clothing", "return").allowed_reasons


@pytest.mark.parametrize("kind", ["return", "replacement"])
@pytest.mark.parametrize(
    "instant,code",
    [
        (DELIVERY - timedelta(microseconds=1), "NOT_DELIVERED"),
        (DELIVERY, "ELIGIBLE"),
        (datetime(2026, 12, 9, 18, 29, 59, tzinfo=UTC), "ELIGIBLE"),
        (datetime(2026, 12, 9, 18, 30, tzinfo=UTC), "WINDOW_EXPIRED"),
    ],
)
def test_local_window(kind, instant, code):
    replacement = kind == "replacement"
    result = check_terms(
        kind,
        REPLACE if replacement else RETURN,
        DELIVERY,
        "damaged",
        FixedClock(instant),
        replacement_type="same_product" if replacement else None,
    )
    assert result.code == code


def test_disabled_distinct_from_missing_and_naive_rejected():
    disabled = dict(RETURN, allowed=False, window_days=None, allowed_reasons=[])
    result = check_terms("return", disabled, DELIVERY, "damaged", FixedClock(DELIVERY))
    assert result.code == "POLICY_DISABLED" and result.review_code is None
    with pytest.raises(ValueError):
        check_terms(
            "return",
            RETURN,
            DELIVERY.replace(tzinfo=None),
            "damaged",
            FixedClock(DELIVERY),
        )
