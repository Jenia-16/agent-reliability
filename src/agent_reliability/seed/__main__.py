"""Validate offline, inspect, verify on test, or apply to a selected local target."""

import argparse
from collections import Counter
from subprocess import SubprocessError

from .dataset import fingerprint, generate
from .definitions import AS_OF, VERSION
from .validation import validate


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("validate")
    for name in ("inspect", "verify", "apply"):
        command = commands.add_parser(name, allow_abbrev=False)
        targets = (
            ["shopsphere_test"]
            if name == "verify"
            else ["shopsphere_test", "shopsphere"]
        )
        command.add_argument("--target", required=True, choices=targets)
        if name != "verify":
            command.add_argument(
                "--confirm", required=name == "apply", choices=[VERSION]
            )
    args = parser.parse_args()
    if args.command != "validate":
        if args.target == "shopsphere" and args.confirm != VERSION:
            parser.error(f"Development requires --confirm {VERSION}")
        from sqlalchemy.exc import SQLAlchemyError

        from .loader import CommitUncertain, Conflict, run

        try:
            result = run(
                args.command, args.target, confirm=getattr(args, "confirm", None)
            )
        except CommitUncertain as exc:
            parser.exit(2, f"{exc}\n")
        except Conflict as exc:
            parser.exit(1, f"Refused conflicting data. {exc}\n")
        except (RuntimeError, ValueError, SQLAlchemyError, OSError, SubprocessError):
            parser.exit(
                1,
                "Database check failed. Check the selector, identity, schema and locks.\n",
            )
        print(
            args.target,
            result,
            {
                "inspect": "(read only)",
                "verify": "(rolled back)",
                "apply": "(committed)",
            }[args.command],
        )
        return
    data = generate()
    validate(data)
    print(VERSION, AS_OF.isoformat())
    for name, rows in data.tables.items():
        print(name, len(rows))
        for field in (
            "membership_tier",
            "refund_destination_verified",
            "is_active",
            "category",
            "order_status",
            "payment_method",
            "payment_status",
            "refund_type",
            "replacement_type",
            "status",
            "priority",
            "authorization_source",
            "action_type",
        ):
            if field in next(iter(rows.values())):
                print(" ", field, dict(Counter(row[field] for row in rows.values())))
    print("Total", sum(map(len, data.tables.values())))
    print("SHA-256", fingerprint(data))


if __name__ == "__main__":
    main()
