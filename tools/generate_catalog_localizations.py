#!/usr/bin/env python3
"""Generate offline translations for every curated ASTRIX character/weapon description.

Required environment:
  AZURE_TRANSLATOR_KEY
  AZURE_TRANSLATOR_REGION

Run from the repository root:
  python tools/generate_catalog_localizations.py

The script is resumable: existing per-language JSON entries are preserved and
only missing source hashes are submitted to Azure Translator.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from museum import catalog  # noqa: E402

TARGETS = {"vi": "vi", "ja": "ja", "zh-CN": "zh-Hans", "hi": "hi"}
OUTPUT_DIR = ROOT / "museum" / "data" / "catalog_localizations"
ENDPOINT = "https://api.cognitive.microsofttranslator.com/translate"


def source_key(text: str) -> str:
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()


def collect_sources() -> list[str]:
    values: set[str] = set()

    for description in getattr(catalog, "CHARACTER_DESCRIPTIONS", {}).values():
        if isinstance(description, str) and description.strip():
            values.add(description.strip())

    for description in getattr(catalog, "WEAPON_DESCRIPTIONS", {}).values():
        if isinstance(description, str) and description.strip():
            values.add(description.strip())

    weapon_catalog = getattr(catalog, "WEAPON_CATALOG_DESCRIPTIONS", {})
    for game_records in weapon_catalog.values():
        if not isinstance(game_records, dict):
            continue
        for record in game_records.values():
            if not isinstance(record, dict):
                continue
            description = str(
                record.get("description") or record.get("short_description") or ""
            ).strip()
            if description and not description.startswith(
                "A verified in-game description is not available"
            ):
                values.add(description)

    return sorted(values, key=lambda value: (len(value), value))


def load_pack(locale: str) -> dict:
    path = OUTPUT_DIR / f"{locale}.json"
    if not path.exists():
        return {"schema_version": 1, "source_language": "en",
                "target_language": locale, "translations": {}}
    with path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict) or not isinstance(payload.get("translations"), dict):
        raise ValueError(f"Invalid translation pack: {path}")
    return payload


def save_pack(locale: str, pack: dict) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / f"{locale}.json"
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(pack, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def translate_batch(texts: list[str], target: str, key: str, region: str) -> list[str]:
    query = urllib.parse.urlencode({
        "api-version": "3.0",
        "from": "en",
        "to": target,
        "textType": "plain",
    })
    request = urllib.request.Request(
        f"{ENDPOINT}?{query}",
        data=json.dumps([{"Text": text} for text in texts], ensure_ascii=False).encode("utf-8"),
        headers={
            "Ocp-Apim-Subscription-Key": key,
            "Ocp-Apim-Subscription-Region": region,
            "Content-Type": "application/json; charset=UTF-8",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=90) as response:
        payload = json.loads(response.read().decode("utf-8"))
    translated = []
    for item in payload:
        translations = item.get("translations") or []
        translated.append(str(translations[0].get("text", "")) if translations else "")
    if len(translated) != len(texts) or any(not value.strip() for value in translated):
        raise RuntimeError("Translator returned an incomplete batch; stopping without marking it complete.")
    return translated


def batches(values: list[str], max_items: int = 40, max_chars: int = 38000):
    batch: list[str] = []
    size = 0
    for value in values:
        if batch and (len(batch) >= max_items or size + len(value) > max_chars):
            yield batch
            batch, size = [], 0
        if len(value) > max_chars:
            # Azure's per-item limit is lower than the total request limit.
            raise ValueError(f"One description is too long for a single translation request ({len(value)} chars).")
        batch.append(value)
        size += len(value)
    if batch:
        yield batch


def main() -> int:
    key = os.environ.get("AZURE_TRANSLATOR_KEY", "").strip()
    region = os.environ.get("AZURE_TRANSLATOR_REGION", "").strip()
    if not key or not region:
        print("Missing AZURE_TRANSLATOR_KEY or AZURE_TRANSLATOR_REGION.", file=sys.stderr)
        return 2

    sources = collect_sources()
    print(f"Found {len(sources)} unique curated English descriptions.")
    for locale, target in TARGETS.items():
        pack = load_pack(locale)
        translations = pack["translations"]
        missing = [text for text in sources if source_key(text) not in translations]
        print(f"{locale}: {len(translations)} already translated; {len(missing)} remaining.")
        completed = 0
        for batch in batches(missing):
            results = translate_batch(batch, target, key, region)
            for source, translated in zip(batch, results):
                translations[source_key(source)] = translated.strip()
            completed += len(batch)
            pack["description_count"] = len(translations)
            save_pack(locale, pack)
            print(f"  {locale}: {completed}/{len(missing)} new descriptions saved.")
            time.sleep(0.15)
        pack["description_count"] = len(translations)
        save_pack(locale, pack)
    print("All offline catalog translation packs generated.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
