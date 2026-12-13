"""Read-only maintenance audits for ASTRIX runtime storage and artwork assets.

This module never edits, repairs, deletes, or uploads user data. It reports only
aggregate counts and filesystem health metadata for the private Owner panel.
"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

from PIL import Image, UnidentifiedImageError

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif"}
DEFAULT_ASSET_ROOTS = ("images", "Curio", "geode", "ae", "gi", "hsr", "wuwa", "zzz", "assets/astrix-art")
DISK_WARNING_BYTES = 100 * 1024 * 1024
DISK_CRITICAL_BYTES = 25 * 1024 * 1024


def _audit_json_file(path: str, label: str, *, required: bool) -> dict:
    result = {"label": label, "status": "ok", "exists": False, "records": 0, "bytes": 0}
    if not path or not os.path.isfile(path):
        result["status"] = "critical" if required else "warning"
        result["message"] = "Missing"
        return result
    result["exists"] = True
    try:
        result["bytes"] = os.path.getsize(path)
        if result["bytes"] <= 0:
            raise ValueError("empty file")
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        if not isinstance(data, dict):
            raise ValueError("top-level JSON value is not an object")
        result["records"] = sum(
            1 for key, value in data.items()
            if not str(key).startswith("_") and isinstance(value, dict)
        )
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError):
        result["status"] = "critical" if required else "warning"
        result["message"] = "Unreadable or invalid JSON"
    return result


def audit_runtime(
    save_path: str,
    backup_path: str | None = None,
    *,
    asset_roots: tuple[str, ...] = DEFAULT_ASSET_ROOTS,
    remote_push_blocked: bool = False,
    remote_conflict: bool = False,
    remote_status_detail: str = "",
) -> dict:
    """Audit save/backup JSON, disk headroom and artwork files without mutation."""
    backup_path = backup_path or f"{save_path}.bak"
    main = _audit_json_file(save_path, "Primary save", required=True)
    backup = _audit_json_file(backup_path, "Local backup", required=False)
    checks = [main, backup]
    issues: list[str] = []

    for item in checks:
        if item["status"] != "ok":
            issues.append(f"{item['label']}: {item.get('message', item['status'])}")

    try:
        disk_path = os.path.dirname(os.path.abspath(save_path)) or "."
        free_bytes = shutil.disk_usage(disk_path).free
        disk_status = (
            "critical" if free_bytes < DISK_CRITICAL_BYTES
            else "warning" if free_bytes < DISK_WARNING_BYTES
            else "ok"
        )
    except OSError:
        free_bytes = 0
        disk_status = "warning"
    bytes_per_player = (
        max(1, (main["bytes"] + main["records"] - 1) // main["records"])
        if main["records"] > 0 else 0
    )
    # Conservative planning estimate: reserve one full local backup copy.
    estimated_total_players = (
        main["records"] + free_bytes // (bytes_per_player * 2)
        if bytes_per_player else None
    )
    checks.append({
        "label": "Disk headroom",
        "status": disk_status,
        "free_bytes": free_bytes,
        "bytes_per_player": bytes_per_player,
        "estimated_total_players": estimated_total_players,
    })
    if disk_status != "ok":
        issues.append("Disk headroom is low or unavailable")

    artwork_files = 0
    empty_artwork = 0
    missing_roots: list[str] = []
    for root in asset_roots:
        if not os.path.isdir(root):
            missing_roots.append(root)
            continue
        for current, dirs, files in os.walk(root, followlinks=False):
            dirs[:] = [name for name in dirs if not os.path.islink(os.path.join(current, name))]
            for name in files:
                path = os.path.join(current, name)
                if Path(name).suffix.lower() not in IMAGE_SUFFIXES:
                    continue
                artwork_files += 1
                try:
                    if os.path.islink(path) or os.path.getsize(path) <= 0:
                        empty_artwork += 1
                        continue
                    # Verify the actual image container, not just its file size.
                    # Pillow's verify() checks structure without fully decoding
                    # or retaining large artwork in memory.
                    with Image.open(path) as artwork:
                        artwork.verify()
                except (OSError, ValueError, SyntaxError, UnidentifiedImageError):
                    empty_artwork += 1
    artwork_status = "critical" if empty_artwork else "warning" if missing_roots else "ok"
    checks.append({
        "label": "Artwork assets",
        "status": artwork_status,
        "files": artwork_files,
        "empty_or_unreadable": empty_artwork,
        "missing_roots": len(missing_roots),
    })
    if empty_artwork:
        issues.append(f"{empty_artwork} empty or unreadable artwork files")
    if missing_roots:
        issues.append(f"{len(missing_roots)} expected artwork directories are missing")

    remote_status = "critical" if remote_conflict else "warning" if remote_push_blocked else "ok"
    checks.append({
        "label": "Remote backup sync",
        "status": remote_status,
        "push_blocked": bool(remote_push_blocked),
        "conflict": bool(remote_conflict),
        "detail": str(remote_status_detail or "")[:80],
    })
    if remote_conflict:
        issues.append("Remote backup conflict needs manual review")
    elif remote_push_blocked:
        issues.append("Remote backup pushes are paused")

    severity = (
        "critical" if any(item["status"] == "critical" for item in checks)
        else "warning" if issues
        else "ok"
    )
    return {
        "severity": severity,
        "checks": checks,
        "issues": issues,
        "artwork_files": artwork_files,
        "empty_artwork": empty_artwork,
        "save_records": main["records"],
        "backup_records": backup["records"],
        "disk_free_bytes": free_bytes,
        "save_bytes": main["bytes"],
        "bytes_per_player": bytes_per_player,
        "estimated_total_players": estimated_total_players,
    }