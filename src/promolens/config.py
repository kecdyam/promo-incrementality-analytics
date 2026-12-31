"""Runtime configuration. Every setting can be overridden with an environment variable or .env."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SOURCE_COMMIT = "5b5d06192b9856edd04e4d405787af2f2e4a1fef"


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    output_dir: Path
    sql_dir: Path
    source_base_url: str
    download_retries: int
    download_timeout_s: int
    log_level: str
    bootstrap_reps: int
    random_seed: int

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def landing_dir(self) -> Path:
        return self.data_dir / "landing"

    @property
    def bi_dir(self) -> Path:
        return self.data_dir / "bi"

    @property
    def warehouse_path(self) -> Path:
        return self.data_dir / "warehouse.duckdb"


def _path(name: str, default: str) -> Path:
    value = Path(os.getenv(name, default)).expanduser()
    return value if value.is_absolute() else PROJECT_ROOT / value


def load_settings() -> Settings:
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    return Settings(
        data_dir=_path("PROMOLENS_DATA_DIR", "data"),
        output_dir=_path("PROMOLENS_OUTPUT_DIR", "outputs"),
        sql_dir=PROJECT_ROOT / "sql",
        source_base_url=os.getenv(
            "PROMOLENS_SOURCE_URL",
            f"https://raw.githubusercontent.com/bradleyboehmke/completejourney/{SOURCE_COMMIT}/data",
        ).rstrip("/"),
        download_retries=int(os.getenv("PROMOLENS_DOWNLOAD_RETRIES", "4")),
        download_timeout_s=int(os.getenv("PROMOLENS_DOWNLOAD_TIMEOUT_S", "120")),
        log_level=os.getenv("PROMOLENS_LOG_LEVEL", "INFO").upper(),
        bootstrap_reps=int(os.getenv("PROMOLENS_BOOTSTRAP_REPS", "400")),
        random_seed=int(os.getenv("PROMOLENS_SEED", "8451")),
    )
