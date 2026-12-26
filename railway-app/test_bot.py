from bot import collect, PLATFORMS

def test_four_platforms():
    assert len(PLATFORMS) == 4
    assert {r["platform"] for r in collect()} == set(PLATFORMS)

def test_mock_not_real():
    assert all(r["mode"] == "mock" and not r["eligible"] for r in collect())

def test_links_https():
    assert all(r["url"].startswith("https://") for r in collect())
