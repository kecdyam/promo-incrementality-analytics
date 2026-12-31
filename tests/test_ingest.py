import hashlib

import pandas as pd
import pytest
import requests

from promolens import ingest, landing


class FakeResponse:
    def __init__(self, body: bytes, status: int = 200):
        self.body, self.status = body, status

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def raise_for_status(self):
        if self.status >= 400:
            raise requests.HTTPError(str(self.status))

    def iter_content(self, size):
        yield self.body


GOOD = b"payload"
SHA = hashlib.sha256(GOOD).hexdigest()


def run(tmp_path, monkeypatch, responses, retries=3):
    calls, waits = iter(responses), []
    monkeypatch.setattr(ingest.requests, "get", lambda *a, **k: next(calls))
    fetched = ingest.fetch("http://x", tmp_path / "f.rds", SHA, retries, 1, sleep=waits.append)
    return fetched, waits


def test_retries_then_succeeds(tmp_path, monkeypatch):
    fetched, waits = run(tmp_path, monkeypatch, [FakeResponse(b"", 503), FakeResponse(GOOD)])
    assert fetched and waits == [2.0]
    assert (tmp_path / "f.rds").read_bytes() == GOOD


def test_corrupt_download_is_rejected_and_leaves_no_file(tmp_path, monkeypatch):
    with pytest.raises(ingest.IngestionError):
        run(tmp_path, monkeypatch, [FakeResponse(b"bad")] * 3)
    assert list(tmp_path.iterdir()) == []


def test_verified_file_is_not_downloaded_again(tmp_path, monkeypatch):
    (tmp_path / "f.rds").write_bytes(GOOD)
    fetched, _ = run(tmp_path, monkeypatch, [])
    assert not fetched


def test_evening_sale_stays_on_its_local_day():
    # 01:30 UTC on 2 July is 21:30 on 1 July in the store.
    frame = pd.DataFrame({"transaction_timestamp": pd.to_datetime(["2017-07-02 01:30", "2017-01-02 01:30"])})
    local = landing.localise_timestamps(frame)["transaction_timestamp"]
    assert local.tolist() == [pd.Timestamp("2017-07-01 21:30"), pd.Timestamp("2017-01-01 20:30")]
