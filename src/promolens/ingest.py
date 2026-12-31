"""Download the source files, pinned to one commit and verified by SHA-256."""

from __future__ import annotations

import hashlib
import logging
import time
from collections.abc import Callable
from pathlib import Path

import requests

from promolens.config import Settings

log = logging.getLogger(__name__)

SOURCE_FILES: dict[str, str] = {
    "transactions.rds": "1fa0700033f1e5d9bb6b09e2be063d8d68474d346e95c50f2833e09d083e0007",
    "promotions.rds": "15a729fdad31b10d3afedb058da31bcd6e9e68cb0207a43b3121264cd80198ba",
    "products.rda": "a80c6df33623b4af296ae9f317a6647e369db7e8ce7e7baed0e1bf44b9d979e5",
    "demographics.rda": "8b80455bc841003b64e47f5e5c2221f6093b995e923d59e72a1f852c7e268980",
    "campaigns.rda": "33c7b3dc1bc722d465f97416fb1327c6a9a640190e464c73e354bce8c001a772",
    "campaign_descriptions.rda": "601bd17ea1a6de92cc288f393164813fbaf293b997d44054dcf1f3ebbe8dacee",
    "coupons.rda": "4d87effce5b8813c0934b581a83292707347577743320ca746878de89cc16f34",
    "coupon_redemptions.rda": "4b68148175ed19300bb2615d68d1a0300a5f971db3240819ab5d92e5919e1598",
}


class IngestionError(RuntimeError):
    """A source file could not be fetched or did not match its expected checksum."""


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def fetch(
    url: str,
    target: Path,
    expected_sha: str,
    retries: int,
    timeout: int,
    sleep: Callable[[float], None] = time.sleep,
) -> bool:
    """Fetch one file. Returns False when a verified copy is already on disk."""
    if target.exists() and sha256(target) == expected_sha:
        log.info("cached %s", target.name)
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(target.suffix + ".part")
    for attempt in range(1, retries + 1):
        try:
            with requests.get(url, stream=True, timeout=timeout) as response:
                response.raise_for_status()
                with partial.open("wb") as handle:
                    for block in response.iter_content(1 << 20):
                        handle.write(block)
            actual = sha256(partial)
            if actual != expected_sha:
                raise IngestionError(f"checksum mismatch for {target.name}: {actual}")
            partial.replace(target)
            log.info("fetched %s (%.1f MB)", target.name, target.stat().st_size / 1e6)
            return True
        except (requests.RequestException, IngestionError) as error:
            partial.unlink(missing_ok=True)
            if attempt == retries:
                raise IngestionError(f"{target.name}: gave up after {retries} tries") from error
            wait = 2.0**attempt
            log.warning("%s: %s; retry %d in %.0fs", target.name, error, attempt, wait)
            sleep(wait)
    raise AssertionError("unreachable")


def ingest(settings: Settings) -> int:
    """Fetch every source file; returns how many were downloaded this time."""
    return sum(
        fetch(
            f"{settings.source_base_url}/{name}",
            settings.raw_dir / name,
            digest,
            settings.download_retries,
            settings.download_timeout_s,
        )
        for name, digest in SOURCE_FILES.items()
    )
