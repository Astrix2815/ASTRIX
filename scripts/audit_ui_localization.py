#!/usr/bin/env python3
"""Static audit of player-facing Python UI literals.

The scanner is intentionally report-only at first: existing ASTRIX code contains
legacy phrase-registry coverage and canonical game data that require human review.
It reports literal copy found at Discord message, embed, component and command
metadata construction sites, together with locales that still fall back to source.
"""
from __future__ import annotations

import argparse
import ast
import json
import re
from pathlib import Path
from functools import lru_cache
from typing import Any

from museum.i18n import PHRASES, ui_text
from museum.language_policy import SELECTABLE_LANGUAGE_CODES

ACTIVE_LOCALES = tuple(code for code in SELECTABLE_LANGUAGE_CODES if code != "en")
I18N_MODULES = {
    "i18n.py",
    "extra_ui_i18n.py",
    "arcade_i18n.py",
    "build_i18n.py",
    "help_i18n.py",
}
MESSAGE_CALLS = {
    "send",
    "reply",
    "send_message",
    "followup.send",
    "response.send_message",
    "followup.send_message",
    "edit_original_response",
    "edit",
}
EMBED_CALLS = {"Embed", "discord.Embed"}
FIELD_CALLS = {"add_field"}
COMPONENT_CALLS = {
    "Button",
    "Select",
    "SelectOption",
    "discord.SelectOption",
    "TextDisplay",
    "TextInput",
    "Label",
    "Modal",
}
COMPONENT_VISIBLE_KEYWORDS = {"content", "description", "label", "placeholder", "text"}
COMMAND_VISIBLE_KEYWORDS = {"description"}
LOCALIZER_NAMES = {
    "ui_text",
    "language_text",
    "help_text",
    "build_text",
    "localize_embed",
    "localize_view",
    "localize_modal",
    "translate_catalog_description",
    "_send_ui",
    "_send_localized",
    "_ui_format",
}


def dotted_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        prefix = dotted_name(node.value)
        return f"{prefix}.{node.attr}" if prefix else node.attr
    return ""


def call_kind(call: ast.Call) -> str | None:
    name = dotted_name(call.func)
    short = name.rsplit(".", 1)[-1]
    if name in MESSAGE_CALLS or short in MESSAGE_CALLS:
        return "message"
    if name in EMBED_CALLS or short == "Embed":
        return "embed"
    if short in FIELD_CALLS:
        return "embed_field"
    if short in COMPONENT_CALLS or short in {"button", "select"}:
        return "component"
    if short in {"hybrid_command", "command"}:
        return "discord_metadata"
    if short in {"set_footer", "set_author"}:
        return "embed_metadata"
    return None


def _literal_candidates(call: ast.Call, kind: str):
    if kind == "message":
        if call.args:
            field = "text" if dotted_name(call.func).rsplit(".", 1)[-1] == "TextDisplay" else "content"
            yield field, call.args[0]
        for keyword in call.keywords:
            if keyword.arg in {"content", "title", "description"}:
                yield keyword.arg, keyword.value
    elif kind == "embed":
        for keyword in call.keywords:
            if keyword.arg in {"title", "description"}:
                yield keyword.arg, keyword.value
    elif kind == "embed_field":
        for keyword in call.keywords:
            if keyword.arg in {"name", "value"}:
                yield keyword.arg, keyword.value
    elif kind == "embed_metadata":
        key = "text" if dotted_name(call.func).endswith("set_footer") else "name"
        for keyword in call.keywords:
            if keyword.arg == key:
                yield key, keyword.value
    elif kind == "component":
        for keyword in call.keywords:
            if keyword.arg in COMPONENT_VISIBLE_KEYWORDS:
                yield keyword.arg, keyword.value
        if call.args:
            yield "content", call.args[0]
    elif kind == "discord_metadata":
        # Command names and option values are stable identifiers, not localized UI.
        for keyword in call.keywords:
            if keyword.arg in COMMAND_VISIBLE_KEYWORDS:
                yield keyword.arg, keyword.value


def _is_wrapped_in_localizer(parents: list[ast.AST]) -> bool:
    for parent in parents:
        if isinstance(parent, ast.Call):
            name = dotted_name(parent.func).rsplit(".", 1)[-1]
            if name in LOCALIZER_NAMES:
                return True
    return False


def _placeholder_name(node: ast.AST) -> str:
    """Return a stable, readable placeholder for a dynamic f-string expression."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Subscript):
        key = node.slice
        if isinstance(key, ast.Constant) and isinstance(key.value, str):
            return key.value
        return _placeholder_name(node.value)
    if isinstance(node, ast.Call):
        # Common mapping access: player.get("coins") -> {coins}.
        if (
            isinstance(node.func, ast.Attribute)
            and node.func.attr == "get"
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            return node.args[0].value
        if isinstance(node.func, ast.Attribute):
            return node.func.attr
        if isinstance(node.func, ast.Name):
            return node.func.id
    if isinstance(node, ast.BinOp):
        return _placeholder_name(node.left)
    if isinstance(node, ast.FormattedValue):
        return _placeholder_name(node.value)
    return "value"


def _source_text(node: ast.AST) -> tuple[str | None, bool]:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value, False
    if isinstance(node, ast.JoinedStr):
        pieces = []
        dynamic = False
        for value in node.values:
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                pieces.append(value.value)
            elif isinstance(value, ast.FormattedValue):
                dynamic = True
                pieces.append("{" + _placeholder_name(value.value) + "}")
            else:
                dynamic = True
                pieces.append("{value}")
        return "".join(pieces), dynamic
    return None, False


def _static_template_anchor(value: str) -> str:
    return re.sub(r"\{[^{}]+\}", "", value).strip()


def _is_probably_nonprose(value: str) -> bool:
    text = value.strip()
    anchor = _static_template_anchor(text)
    if len(anchor) < 3 or sum(char.isalpha() for char in anchor) < 3:
        return True
    timestamp_lines = [line.strip() for line in text.splitlines() if line.strip()]
    if timestamp_lines and all(
        re.fullmatch(r"<t:\{[A-Za-z_][A-Za-z0-9_]*\}:[tTdDfFR]>", line)
        for line in timestamp_lines
    ):
        return True
    if text.startswith(("http://", "https://", "discord://")):
        return True
    if text.startswith(("/", "a ", "a!", "!", "<@")) and (" " not in text or text.startswith("a ")):
        return True
    return False


@lru_cache(maxsize=8192)
def _untranslated_locales(value: str) -> list[str]:
    if _is_probably_nonprose(value):
        return []
    missing = []
    has_template = "{" in value and "}" in value
    extra_phrases = {}
    if has_template:
        try:
            from museum.extra_ui_i18n import EXTRA_UI_PHRASES
            extra_phrases = EXTRA_UI_PHRASES
        except Exception:
            extra_phrases = {}
    for locale in ACTIVE_LOCALES:
        try:
            if has_template:
                catalog = dict(PHRASES.get(locale, {}))
                catalog.update(extra_phrases.get(locale, {}))
                registered = catalog.get(value)
                if isinstance(registered, str) and registered != value:
                    continue
            translated = ui_text(locale, value)
        except Exception:
            translated = value
        if translated == value:
            missing.append(locale)
    return missing


class UiLiteralVisitor(ast.NodeVisitor):
    def __init__(self, path: str):
        self.path = path
        self.parents: list[ast.AST] = []
        self.findings: list[dict[str, Any]] = []

    def visit_ClassDef(self, node: ast.ClassDef):
        # Modal subclasses often declare their visible title in class keywords.
        for keyword in node.keywords:
            if keyword.arg == "title":
                value, dynamic = _source_text(keyword.value)
                if value and not _is_probably_nonprose(value):
                    missing = _untranslated_locales(value)
                    if missing:
                        self.findings.append({
                            "file": self.path,
                            "line": getattr(keyword.value, "lineno", node.lineno),
                            "call": f"class {node.name}",
                            "field": "title",
                            "source": value[:500],
                            "dynamic_template": dynamic,
                            "missing_locales": missing,
                        })
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call):
        kind = call_kind(node)
        if kind and not _is_wrapped_in_localizer(self.parents + [node]):
            for field, value_node in _literal_candidates(node, kind):
                value, dynamic = _source_text(value_node)
                if not value or _is_probably_nonprose(value):
                    continue
                missing = _untranslated_locales(value)
                if missing:
                    self.findings.append({
                        "file": self.path,
                        "line": getattr(value_node, "lineno", node.lineno),
                        "call": dotted_name(node.func),
                        "field": field,
                        "source": value[:500],
                        "dynamic_template": dynamic,
                        "missing_locales": missing,
                    })
        self.parents.append(node)
        self.generic_visit(node)
        self.parents.pop()


def scan_python_file(path: Path, root: Path) -> list[dict[str, Any]]:
    relative = path.relative_to(root).as_posix()
    if path.name in I18N_MODULES:
        return []
    try:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=relative)
    except (OSError, SyntaxError, UnicodeDecodeError):
        return []
    visitor = UiLiteralVisitor(relative)
    visitor.visit(tree)

    # Defensive AST pass: decorator and metadata calls can be visited outside
    # ordinary statement ancestry. Keep the scanner report-only, but ensure
    # visible footer/author/text/option labels are never silently skipped.
    findings = list(visitor.findings)
    seen = {
        (item.get("line"), item.get("call"), item.get("field"), item.get("source"))
        for item in findings
    }
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        kind = call_kind(node)
        if not kind:
            continue
        for field, value_node in _literal_candidates(node, kind):
            value, dynamic = _source_text(value_node)
            if not value or _is_probably_nonprose(value):
                continue
            # Dynamic templates are checked through the same runtime matcher
            # as literal copy. Marking every f-string missing bypasses the
            # phrase registry and creates false positives for translated UI.
            missing = _untranslated_locales(value)
            if not missing:
                continue
            key = (getattr(value_node, "lineno", node.lineno), dotted_name(node.func), field, value[:500])
            if key in seen:
                continue
            seen.add(key)
            findings.append({
                "file": relative,
                "line": getattr(value_node, "lineno", node.lineno),
                "call": dotted_name(node.func),
                "field": field,
                "source": value[:500],
                "dynamic_template": dynamic,
                "missing_locales": missing,
            })
    return findings


def scan_repository(root: Path) -> dict[str, Any]:
    findings = []
    for path in sorted(root.rglob("*.py")):
        if any(part in {"tests", "__pycache__", ".venv", "build_data"} for part in path.parts):
            continue
        if path.name in I18N_MODULES:
            continue
        findings.extend(scan_python_file(path, root))
    by_file: dict[str, int] = {}
    for item in findings:
        by_file[item["file"]] = by_file.get(item["file"], 0) + 1
    return {
        "active_locales": ["en", *ACTIVE_LOCALES],
        "future_locales_excluded": ["es", "fr", "de"],
        "finding_count": len(findings),
        "file_count": len(by_file),
        "by_file": dict(sorted(by_file.items())),
        "findings": findings,
        "note": (
            "Report-only heuristic. Review canonical data, command syntax, user content, "
            "dynamically assembled templates and false positives before remediation."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    report = scan_repository(args.root.resolve())
    serialized = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(serialized + "\n", encoding="utf-8")
    print(json.dumps({
        "finding_count": report["finding_count"],
        "file_count": report["file_count"],
        "top_files": sorted(
            report["by_file"].items(), key=lambda item: (-item[1], item[0])
        )[:20],
        "output": str(args.output) if args.output else None,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
