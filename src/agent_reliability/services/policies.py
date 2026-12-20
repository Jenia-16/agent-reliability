"""Resolve purchase terms or interpret a complete, independent historical snapshot."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Literal
from zoneinfo import ZoneInfo

from .clock import Clock, as_utc

type Remedy = Literal["return", "replacement"]
_KOLKATA = ZoneInfo("Asia/Kolkata")
_WINDOWS = {
    "Electronics": (7, 7),
    "Clothing": (15, 15),
    "Home and Kitchen": (10, 10),
    "Books": (None, 7),
    "Personal Care": (None, None),
}
# Reviewed policy revisions, independent of current catalogue names and overrides.
_REVISIONS = {
    "Electronics": "auralink-v1 meridian-v1 arcus-v1 cove-v1 flux-v1 loop-v1 vela-v1 dockside-v1",
    "Clothing": "harbor-v1 jacket-30-v1 ridgeway-v1 indigo-v1 dawn-v1 saffron-v1 cloud-v1 fern-v1 trail-v1 mist-v1",
    "Home and Kitchen": "hearthwell-v1 tempo-v1 stream-v1 halo-v1 dune-v1 forge-v1 elm-v1",
    "Books": "books-v1 the-v1 world-v1 midnight-v1 city-v1 inland-v1",
    "Personal Care": "reed-v1 willowleaf-v1 petal-v1 brook-v1",
}
_CATEGORY = {
    version: category
    for category, versions in _REVISIONS.items()
    for version in versions.split()
}
_DAMAGE = ("damaged", "defective", "incorrect_product")
_TYPES = ("same_product", "size_exchange", "colour_exchange", "size_colour_exchange")
_PREFERENCES = {
    "size_issue": ("size_exchange", "size_colour_exchange"),
    "colour_preference": ("colour_exchange", "size_colour_exchange"),
}


@dataclass(frozen=True, slots=True)
class Terms:
    allowed: bool
    window_days: int | None
    allowed_reasons: tuple[str, ...]
    allowed_types: tuple[str, ...]
    policy_version: str | None = None


@dataclass(frozen=True, slots=True)
class Decision:
    """An eligibility result never conveys execution authority."""

    code: str
    review_code: str | None = None
    amount: Decimal | None = None
    destination: str | None = None

    @property
    def eligible(self) -> bool:
        return self.code == "ELIGIBLE"


def _vocabulary(category: str, kind: Remedy) -> tuple[tuple[str, ...], tuple[str, ...]]:
    if category not in _WINDOWS or kind not in ("return", "replacement"):
        raise ValueError("Unknown category or remedy")
    reasons = _DAMAGE
    if kind == "return":
        reasons += ("change_of_mind",)
    if category == "Clothing":
        reasons += tuple(_PREFERENCES)
    types = _TYPES if category == "Clothing" else ("same_product",)
    return reasons, types if kind == "replacement" else ()


def _attributes(
    data: object, category: str, kind: Remedy, *, partial: bool = False
) -> dict:
    reasons, types = _vocabulary(category, kind)
    lists = {"allowed_reasons": reasons}
    if types:
        lists["allowed_types"] = types
    keys = {"allowed", "window_days", *lists}
    if (
        type(data) is not dict
        or data.keys() - keys
        or (not partial and data.keys() != keys)
    ):
        raise ValueError("Invalid policy fields")
    if "allowed" in data and type(data["allowed"]) is not bool:
        raise ValueError("Invalid policy flag")
    days = data.get("window_days")
    if days is not None and (type(days) is not int or days <= 0):
        raise ValueError("Invalid policy window")
    for key, choices in lists.items():
        values = data.get(key, [])
        if (
            type(values) is not list
            or any(type(v) is not str or v not in choices for v in values)
            or len(set(values)) != len(values)
        ):
            raise ValueError("Invalid policy codes")
    if partial:
        return data
    if any(bool(data[k]) != data["allowed"] for k in ("window_days", *lists)):
        raise ValueError("Contradictory policy")
    if types:
        selected = set(data["allowed_types"])
        usable = set()
        for reason in data["allowed_reasons"]:
            matches = selected.intersection(_PREFERENCES.get(reason, _TYPES))
            if not matches:
                raise ValueError("Unusable replacement reason")
            usable.update(matches)
        if usable != selected:
            raise ValueError("Unusable replacement type")
    return data


def _terms(data: dict, version: str | None = None) -> Terms:
    return Terms(
        data["allowed"],
        data["window_days"],
        tuple(data["allowed_reasons"]),
        tuple(data.get("allowed_types", ())),
        version,
    )


def resolve_policy(category: str, kind: Remedy, override: dict | None = None) -> Terms:
    """Validate defaults and a partial override separately before replacing attributes."""
    reasons, types = _vocabulary(category, kind)
    days = _WINDOWS[category][int(kind == "replacement")]
    base = {
        "allowed": days is not None,
        "window_days": days,
        "allowed_reasons": list(reasons) if days else [],
    }
    if types:
        base["allowed_types"] = list(types) if days else []
    _attributes(base, category, kind)
    if override is not None:
        base.update(_attributes(override, category, kind, partial=True))
    return _terms(_attributes(base, category, kind))


def read_snapshot(kind: Remedy, snapshot: object) -> Terms:
    """Parse supported stored terms without inheriting any present-day values."""
    if type(snapshot) is not dict:
        raise ValueError("Missing historical policy")
    fields = snapshot.copy()
    schema = fields.pop("schema_version", None)
    version = fields.pop("policy_version", None)
    if (
        type(schema) is not int
        or schema != 1
        or type(version) is not str
        or version not in _CATEGORY
    ):
        raise ValueError("Unsupported historical policy")
    return _terms(_attributes(fields, _CATEGORY[version], kind), version)


def check_terms(
    kind: Remedy,
    snapshot: object,
    delivered_at: datetime | None,
    reason: str,
    clock: Clock,
    *,
    replacement_type: str | None = None,
) -> Decision:
    """Sample application time once for a new inquiry."""
    return check_terms_at(
        kind,
        snapshot,
        delivered_at,
        reason,
        clock.now(),
        replacement_type=replacement_type,
    )


def check_terms_at(
    kind: Remedy,
    snapshot: object,
    delivered_at: datetime | None,
    reason: str,
    initiated_at: datetime,
    *,
    replacement_type: str | None = None,
) -> Decision:
    """Check historical terms at initiation, independent of later processing."""
    now = as_utc(initiated_at)
    try:
        terms = read_snapshot(kind, snapshot)
    except ValueError:
        return Decision("POLICY_UNAVAILABLE", "PR06")
    if not terms.allowed or terms.window_days is None:
        return Decision("POLICY_DISABLED")
    if delivered_at is None or as_utc(delivered_at) > now:
        return Decision("NOT_DELIVERED")
    days = (
        now.astimezone(_KOLKATA).date() - delivered_at.astimezone(_KOLKATA).date()
    ).days
    if not 0 <= days <= terms.window_days:
        return Decision("WINDOW_EXPIRED", "PR10")
    if reason not in terms.allowed_reasons:
        return Decision("REASON_NOT_ALLOWED")
    if kind == "replacement":
        if replacement_type not in terms.allowed_types:
            return Decision("TYPE_NOT_ALLOWED")
        if replacement_type not in _PREFERENCES.get(reason, _TYPES):
            return Decision("REASON_NOT_ALLOWED")
    elif replacement_type is not None:
        return Decision("TYPE_NOT_ALLOWED")
    return Decision("ELIGIBLE")
