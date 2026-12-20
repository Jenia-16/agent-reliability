"""Assemble a fresh dataset without I/O."""

import hashlib
import json
from dataclasses import asdict

from .catalog import catalog
from .customers import customers
from .definitions import AS_OF, VERSION, Dataset
from .operations import refunds, replacements, tickets
from .orders import orders


def generate() -> Dataset:
    data = Dataset()
    customers(data)
    catalog(data)
    orders(data)
    refunds(data)
    replacements(data)
    tickets(data)
    return data


def fingerprint(data: Dataset) -> str:
    payload = dict(version=VERSION, as_of=AS_OF.isoformat(), **asdict(data))
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode()
    ).hexdigest()
