from __future__ import annotations

from scripts.check_no_placeholders import main


def test_production_source_has_no_placeholders() -> None:
    assert main() == 0
