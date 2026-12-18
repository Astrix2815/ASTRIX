"""Offline audit for Dig / Museum / Index catalog completeness."""
from __future__ import annotations
import argparse
import json
from collections import Counter
from museum.catalog import build_registry, find_local_artwork, normalize_section, load_game_rosters
from museum.catalog_integrity import validate_catalog_entries


def build_report() -> dict:
    _pool, entries = build_registry()
    counts = Counter()
    missing_artwork = []
    for entry in entries:
        game = str(entry.get("game") or "UNKNOWN").upper()
        section = normalize_section(str(entry.get("section") or "Characters"))
        counts[f"{game}/{section}"] += 1
        name = str(entry.get("name") or "")
        if name and not find_local_artwork(name, entry):
            missing_artwork.append({"game": game, "section": section, "name": name})
    return {
        "supported_games": ["HSR", "GI", "WUWA", "ZZZ", "AE"],
        "catalog_versions": {game: roster.get("version", "") for game, roster in load_game_rosters().items()},
        "total_entries": len(entries),
        "counts": dict(sorted(counts.items())),
        "entry_names": {
            key: sorted(
                str(entry.get("name") or "")
                for entry in entries
                if f"{str(entry.get('game') or 'UNKNOWN').upper()}/{normalize_section(str(entry.get('section') or 'Characters'))}" == key
            )
            for key in sorted(counts)
        },
        "integrity_issues": validate_catalog_entries(entries),
        "missing_artwork": sorted(missing_artwork, key=lambda row: (row["game"], row["section"], row["name"].casefold())),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict-artwork", action="store_true",
                        help="return a non-zero status when any catalog entry lacks local artwork")
    parser.add_argument("--output", help="also write the JSON report to this path")
    args = parser.parse_args()
    report = build_report()
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    print(rendered)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(rendered + "\n")
    has_integrity_errors = any(
        issue.get("code") in {"duplicate_id", "duplicate_entry", "missing_name", "missing_game"}
        for issue in report["integrity_issues"]
    )
    if has_integrity_errors:
        return 1
    if args.strict_artwork and report["missing_artwork"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
