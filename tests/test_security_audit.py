"""Automated security and privacy scan preventing accidental credential leaks."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

# Patterns that must NEVER appear anywhere in tracked repository files
FORBIDDEN_PATTERNS = [
    (r"kzokzcdhdxpqgmebfxhs", "Disallowed cloud project identifier"),
    (r"billowing-cherry-35898798", "Disallowed database project identifier"),
    (r"ep-floral-sea-be2oosa1", "Disallowed database host"),
    (r"ggr381_collisions_owner", "Disallowed database role name"),
    (r"supabase\.com/dashboard/project/[a-z0-9]+", "Private Supabase dashboard URL"),
    (r"console\.neon\.tech/app/projects/", "Private Neon console URL"),
    (r"ghp_[A-Za-z0-9]{20,}", "GitHub personal access token"),
    (r"-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----", "Private key material"),
    (r"@mail\.utoronto\.ca", "Personal university email address"),
]

SCAN_EXTENSIONS = {".py", ".sql", ".md", ".json", ".geojson", ".csv", ".yml", ".yaml", ".sh", ".env", ".example", ".toml", ".svg"}


class TestSecurityAudit(unittest.TestCase):
    def test_no_credentials_or_private_identifiers_in_repo(self) -> None:
        violations: list[str] = []
        for path in REPO_ROOT.rglob("*"):
            if not path.is_file():
                continue
            if ".git" in path.parts or "__pycache__" in path.parts:
                continue
            if path.name == "test_security_audit.py":
                continue
            if path.suffix.lower() not in SCAN_EXTENSIONS and path.name not in {"Makefile", "Dockerfile", "LICENSE"}:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for pattern, label in FORBIDDEN_PATTERNS:
                if re.search(pattern, text, re.IGNORECASE):
                    violations.append(f"{path.relative_to(REPO_ROOT)}: matched {label}")
        self.assertEqual(violations, [], f"Security scan violations: {violations}")

    def test_no_env_file_present(self) -> None:
        self.assertFalse((REPO_ROOT / ".env").exists(), ".env file must never exist in repository")

    def test_no_large_raw_archives_tracked(self) -> None:
        for path in REPO_ROOT.rglob("*"):
            if not path.is_file() or ".git" in path.parts:
                continue
            size_mb = path.stat().st_size / (1024 * 1024)
            self.assertLess(size_mb, 10.0, f"Unexpected large file (>10 MB) in repository: {path}")


if __name__ == "__main__":
    unittest.main()
