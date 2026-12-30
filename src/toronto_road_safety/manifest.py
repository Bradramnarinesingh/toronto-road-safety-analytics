"""Manifest verification utilities for raw Open Data Toronto & TPS source files."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ManifestCheckResult:
    filename: str
    exists: bool
    bytes_ok: bool
    sha256_ok: bool
    actual_bytes: int | None
    expected_bytes: int
    actual_sha256: str | None
    expected_sha256: str

    @property
    def passed(self) -> bool:
        return self.exists and self.bytes_ok and self.sha256_ok


def compute_sha256(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def load_manifest(manifest_path: Path) -> dict[str, Any]:
    return json.loads(manifest_path.read_text(encoding="utf-8"))


def verify_raw_datasets(raw_dir: Path, manifest_path: Path) -> list[ManifestCheckResult]:
    manifest = load_manifest(manifest_path)
    results: list[ManifestCheckResult] = []
    for entry in manifest["datasets"]:
        target = raw_dir / entry["filename"]
        expected_bytes = int(entry["bytes"])
        expected_sha = str(entry["sha256"]).lower()
        if not target.exists():
            results.append(
                ManifestCheckResult(
                    filename=entry["filename"],
                    exists=False,
                    bytes_ok=False,
                    sha256_ok=False,
                    actual_bytes=None,
                    expected_bytes=expected_bytes,
                    actual_sha256=None,
                    expected_sha256=expected_sha,
                )
            )
            continue

        actual_bytes = target.stat().st_size
        actual_sha = compute_sha256(target)
        results.append(
            ManifestCheckResult(
                filename=entry["filename"],
                exists=True,
                bytes_ok=(actual_bytes == expected_bytes),
                sha256_ok=(actual_sha == expected_sha),
                actual_bytes=actual_bytes,
                expected_bytes=expected_bytes,
                actual_sha256=actual_sha,
                expected_sha256=expected_sha,
            )
        )
    return results
