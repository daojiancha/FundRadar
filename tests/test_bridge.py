from fundradar.bridge.probe import check


def test_upstream_contract():
    assert check()["version"] == "2.1.0"
