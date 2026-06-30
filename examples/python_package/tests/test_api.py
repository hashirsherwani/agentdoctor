from example_pkg import normalize_name


def test_normalize_name_strips_and_title_cases() -> None:
    assert normalize_name("  ada   lovelace ") == "Ada Lovelace"
