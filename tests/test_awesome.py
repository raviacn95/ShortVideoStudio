from adapters.awesome import catalog


def test_awesome_index_is_not_cloned() -> None:
    row = catalog()
    assert row["pin"] == "bc98e517ddca672f55f9857d714fc3ea3c3540b2"
    assert row["cloned"] is False
    assert row["license"] == "CC0-1.0"
