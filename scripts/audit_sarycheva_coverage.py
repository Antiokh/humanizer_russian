#!/usr/bin/env python3
"""Inventory exact source headings and validate SAR traceability.

A direct card is evidence of mapping only, never evidence of complete reading,
atomicity, correctness or corpus calibration. Unmapped headings are a queue,
not necessarily missing rules (titles and response templates may be redundant).
"""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "libraries/ilyakhov/redaktura-skills"
MODES = {"redaktura", "post", "statya", "promo", "ux-copy", "redpolitika"}

def load(path):
    return json.loads(path.read_text(encoding="utf-8"))

def headings(path):
    fence = None
    for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        marker = re.match(r"^\s{0,3}(" + chr(96) + r"{3,}|~{3,})(.*)$", line)
        if fence:
            if marker and marker.group(1)[0] == fence[0] and len(marker.group(1)) >= len(fence) and not marker.group(2).strip():
                fence = None
            continue
        if marker:
            fence = marker.group(1)
            continue
        heading = re.match(r"^(#{1,6})\s+(.+?)\s*$", line)
        if heading:
            yield no, len(heading.group(1)), heading.group(2)

def registered_ids():
    out = set()
    for name in ("ilyakhov", "chukovsky", "gal", "russian"):
        index = load(ROOT / "libraries" / name / "rules.json")
        rows = index.get("rules", []) + index.get("project_derived_rules", [])
        for group in index.get("groups", []):
            rows += load(ROOT / group)["rules"]
        out.update(row["rule_id"] for row in rows)
    from lint_native import PHENOMENON_MAP, _slug
    out.update("NATIVE-" + _slug(name) for name in PHENOMENON_MAP)
    return out

def build():
    lock = load(MODULE / "upstream-lock.json")
    registry = load(MODULE / "rules.json")
    assert registry["source_commit"] == lock["commit"], "registry/lock commit drift"
    cards = registry["rules"]
    assert len({r["rule_id"] for r in cards}) == len(cards), "duplicate SAR rule IDs"
    by_locator = defaultdict(list)
    known = registered_ids()
    for card in cards:
        by_locator[card["source_locator"]].append(card["rule_id"])
        unknown = set(card.get("related_rule_ids", [])) - known
        assert not unknown, (card["rule_id"], sorted(unknown))
    files = []
    seen = set()
    for name in sorted(lock["files"]):
        if not name.endswith(".md") or name.split("/")[0] not in MODES:
            continue
        sections = []
        for line, level, title in headings(MODULE / "upstream" / name):
            locator = "upstream/" + name + "#" + title
            rules = by_locator.get(locator, [])
            seen.add(locator)
            sections.append(dict(line=line, level=level, heading=title, direct_rule_ids=rules,
                                 status="DIRECT_CARD" if rules else "NO_DIRECT_CARD"))
        files.append(dict(path=name, sections=sections))
    assert set(by_locator) <= seen, sorted(set(by_locator) - seen)
    mode_stats = {}
    for mode in sorted(MODES):
        subset = [f for f in files if f["path"].split("/")[0] == mode]
        sections = [s for f in subset for s in f["sections"]]
        mode_stats[mode] = dict(files=len(subset), headings=len(sections),
                                direct_card_headings=sum(bool(s["direct_rule_ids"]) for s in sections))
    return dict(source_commit=lock["commit"], status=registry["status"], rule_count=len(cards),
                automation=dict(Counter(c["automation_level"] for c in cards)),
                visibility=dict(Counter(c["runtime_visibility"] for c in cards)),
                mapped_related_cards=sum(bool(c.get("related_rule_ids")) for c in cards),
                modes=mode_stats, files=files)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    report = build()
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("SAR coverage (direct heading links, not completeness):")
        for mode, data in report["modes"].items():
            print(f"{mode}: {data['files']} files, {data['direct_card_headings']}/{data['headings']} heading occurrences with direct cards")
        print(f"{report['rule_count']} cards; {report['mapped_related_cards']} with validated related-rule links; OK")

if __name__ == "__main__":
    main()
