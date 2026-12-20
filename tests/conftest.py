"""Only explicit integration runs may use PostgreSQL."""

import pytest


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--committed-services",
        action="store_true",
        help="Opt into the separately authorized disposable service race trial",
    )
    parser.addoption(
        "--postgres", action="store_true", help="Enable disposable PostgreSQL tests"
    )
    parser.addoption(
        "--committed-seed",
        action="store_true",
        help="Opt into committed v1 trials and guarded removal of their own rows",
    )


def pytest_collection_modifyitems(
    config: pytest.Config, items: list[pytest.Item]
) -> None:
    if not config.getoption("--postgres"):
        for item in items:
            if "integration" in item.keywords:
                item.add_marker(pytest.mark.skip(reason="requires --postgres"))
