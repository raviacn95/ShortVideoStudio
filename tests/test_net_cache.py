import io
import sys
import urllib.error
from email.message import Message
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import net_cache  # noqa: E402


class Reply(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def http_error(code, retry_after=None):
    headers = Message()
    if retry_after:
        headers["Retry-After"] = retry_after
    return urllib.error.HTTPError("http://x/y", code, "err", headers, None)


def make_opener(outcomes):
    calls = []

    def opener(request, timeout=0):
        calls.append(request.full_url)
        outcome = outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return Reply(outcome)

    opener.calls = calls
    return opener


def test_second_fetch_comes_from_disk(tmp_path):
    opener = make_opener([b"data"])
    kw = dict(opener=opener, sleep=lambda s: None)
    assert net_cache.fetch("http://h/a", tmp_path, **kw) == b"data"
    assert net_cache.fetch("http://h/a", tmp_path, **kw) == b"data"
    assert len(opener.calls) == 1


def test_429_waits_retry_after_then_succeeds(tmp_path):
    waits = []
    opener = make_opener([http_error(429, "7"), b"ok"])
    assert net_cache.fetch("http://h2/a", tmp_path, opener=opener, sleep=waits.append, min_gap_s=0) == b"ok"
    assert 7.0 in waits


def test_401_is_not_retried(tmp_path):
    opener = make_opener([http_error(401), b"never"])
    with pytest.raises(net_cache.FetchError, match="not retried"):
        net_cache.fetch("http://h3/a", tmp_path, opener=opener, sleep=lambda s: None, min_gap_s=0)
    assert len(opener.calls) == 1


def test_gives_up_after_tries(tmp_path):
    opener = make_opener([http_error(503)] * 3)
    with pytest.raises(net_cache.FetchError, match="gave up"):
        net_cache.fetch("http://h4/a", tmp_path, tries=3, opener=opener, sleep=lambda s: None, min_gap_s=0)
    assert len(opener.calls) == 3


def test_expired_cache_is_refetched(tmp_path):
    now = [1000.0]
    opener = make_opener([b"old", b"new"])
    kw = dict(opener=opener, sleep=lambda s: None, clock=lambda: now[0], min_gap_s=0, ttl_days=1)
    assert net_cache.fetch("http://h5/a", tmp_path, **kw) == b"old"
    now[0] += 3 * 86400
    assert net_cache.fetch("http://h5/a", tmp_path, **kw) == b"new"


def test_same_host_requests_are_spaced(tmp_path):
    waits, now = [], [500.0]
    opener = make_opener([b"1", b"2"])
    kw = dict(opener=opener, sleep=waits.append, clock=lambda: now[0], min_gap_s=2.0)
    net_cache.fetch("http://h6/a", tmp_path, **kw)
    net_cache.fetch("http://h6/b", tmp_path, **kw)
    assert any(w > 0 for w in waits)
