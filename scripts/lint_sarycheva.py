"""Supplemental Sarycheva/Arkhipov detectors; same school, separate source IDs.

No automatic edits, no default findings; surface candidates only. Offsets
refer to original Markdown line numbers. Scope: ordinary prose paragraphs.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULES = {r["rule_id"]: r for r in json.loads(
    (ROOT / "libraries/ilyakhov/redaktura-skills/rules.json").read_text(encoding="utf-8")
)["rules"]}
WORD = re.compile(r"[А-Яа-яЁёA-Za-z0-9]+(?:-[А-Яа-яЁёA-Za-z0-9]+)*")
FENCE = re.compile(r"^\s{0,3}(" + chr(96) + r"{3,}|~{3,})")
BLOCK = re.compile(r"^\s*(?:#{1,6}\s|>|\||[-*+]\s|\d+[.)]\s|(?:[-*_]\s*){3,}$)")
INLINE = re.compile(chr(96) + r"+[^" + chr(96) + r"\n]+" + chr(96) + r"+|!?\[[^\]\n]*\]\([^)\n]*\)|https?://\S+|«[^»\n]*»|“[^”\n]*”|\"[^\"\n]*\"")
CONTRAST = re.compile(r"\b(?:это\s+не|не\s+просто|не\s+про)\s+[^.!?;\n]{1,100}?,\s*(?:а|но)\s+[^.!?;\n]{1,100}", re.I)
PRO = re.compile(r"^\s*это\s+(?:не\s+)?про\s+\S", re.I)
ANNOUNCE = re.compile(r"^\s*(?:честная оговорка|важный нюанс|неприятная правда|хорошая новость|ключевой момент|простой вывод)\s*[:.!—–](?:\s|$)", re.I)
HEDGE = re.compile(r"\b(?:как правило|в определ[её]нной степени|во многом|возможно|вероятно|может|могут|способен|способна)\b", re.I)
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")


def _mask(line: str) -> str:
    return INLINE.sub(lambda m: " " * len(m.group()), line).replace("**", "  ").replace("__", "  ")


def paragraphs(text: str):
    """Yield (section, block group, original line, prose); skip markup/quotes."""
    section = group = 0
    fence = None
    front = text.startswith("---\n") or text.startswith("---\r\n")
    buf = []
    start = 1
    for no, raw in enumerate(text.splitlines(), 1):
        if front:
            if no > 1 and raw.strip() == "---":
                front = False
            continue
        match = FENCE.match(raw)
        heading = bool(re.match(r"^\s{0,3}#{1,6}\s", raw))
        if fence or match or BLOCK.match(raw) or not raw.strip():
            if buf:
                yield section, group, start, "\n".join(buf)
                buf = []
            if fence:
                if match and match.group(1)[0] == fence[0] and len(match.group(1)) >= len(fence) and not raw[match.end():].strip():
                    fence = None
                continue
            if match:
                fence = match.group(1)
                group += 1
            elif heading:
                section += 1
                group += 1
            elif raw.strip():
                group += 1
            continue
        masked = _mask(raw)
        if not masked.strip():
            if buf:
                yield section, group, start, "\n".join(buf)
                buf = []
            group += 1
            continue
        if not buf:
            start = no
        buf.append(masked)
    if buf:
        yield section, group, start, "\n".join(buf)


def structural_metrics(text: str) -> dict:
    """Describe explicit Markdown structure, not semantic quality."""
    headings, links = [], []
    list_items = emoji_items = bold_items = 0
    fence = None
    front = text.startswith("---\n") or text.startswith("---\r\n")
    for no, line in enumerate(text.splitlines(), 1):
        if front:
            if no > 1 and line.strip() == "---":
                front = False
            continue
        match = FENCE.match(line)
        if fence:
            if match and match.group(1)[0] == fence[0] and len(match.group(1)) >= len(fence) and not line[match.end():].strip():
                fence = None
            continue
        if match:
            fence = match.group(1)
            continue
        if re.match(r"^\s*>", line):
            continue
        heading = re.match(r"^\s{0,3}(#{1,6})\s", line)
        if heading:
            headings.append(len(heading.group(1)))
        bullet = re.match(r"^\s*(?:[-+*]|\d+[.)])\s+(.*)$", line)
        if bullet:
            list_items += 1
            content = bullet.group(1)
            emoji_items += bool(re.match(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", content))
            bold_items += bool(re.match(r"\*\*[^*]+\*\*", content))
        without_code = re.sub(chr(96) + r"+[^" + chr(96) + r"\n]+" + chr(96) + r"+", "", line)
        links.extend(len(WORD.findall(m.group(1))) for m in re.finditer(r"(?<!!)\[([^\]\n]+)\]\([^)\n]+\)", without_code))
    return {"sar_heading_levels": headings, "sar_link_label_lengths": links,
            "sar_markdown_list_items": list_items, "sar_emoji_list_items": emoji_items,
            "sar_bold_start_list_items": bold_items}


def review(text: str) -> dict:
    findings = []
    sections = {}
    sentence_lengths, paragraph_lengths = [], []
    last = None

    def add(rid, line, excerpt):
        rule = RULES[rid]
        findings.append(dict(rule_id=rid, phenomenon_id=rule["phenomenon_id"],
            source_namespace="SAR", source_locator=rule["source_locator"],
            project_class=rule["project_class"], automation_level="EXTENDED_SOFT",
            verdict="REVIEW", line=line, excerpt=" ".join(excerpt.split())[:180],
            reason=rule["operation"] + " Источник: " + rule["source_locator"],
            operation=rule["operation"], confidence=None))

    for section, group, line, para in paragraphs(text):
        tokens = WORD.findall(para)
        if not tokens:
            continue
        paragraph_lengths.append(len(tokens))
        ss = [s for s in SENT_SPLIT.split(para.strip()) if WORD.search(s)]
        sentence_lengths.extend(len(WORD.findall(s)) for s in ss)
        matches = list(CONTRAST.finditer(para))
        counts = sections.setdefault(section, {"words": 0, "contrast_candidates": 0})
        counts["words"] += len(tokens)
        counts["contrast_candidates"] += len(matches)
        if matches and not para[:matches[0].start()].strip():
            add("SAR-R02", line, matches[0].group())
        if last and last[0:2] == (section, group) and last[2] and matches:
            add("SAR-R03", line + para[:matches[0].start()].count("\n"), matches[0].group())
        if PRO.search(para):
            add("SAR-R04", line, ss[0] if ss else para)
        if ANNOUNCE.search(para):
            add("SAR-R05", line, ss[0] if ss else para)
        opening = tuple(t.lower() for t in tokens[:3])
        if last and last[0:2] == (section, group) and len(opening) == 3 and opening == last[3]:
            add("SAR-R06", line, " ".join(tokens[:3]))
        for m in re.finditer(r"[^.!?]+(?:[.!?]+|$)", para):
            if len({h.group().lower() for h in HEDGE.finditer(m.group())}) >= 3:
                add("SAR-R07", line + para[:m.start()].count("\n") + (1 if m.group().startswith("\n") else 0), m.group())
        last = (section, group, bool(matches), opening)

    # Source ceiling is descriptive, not a judgment or a validated threshold.
    for value in sections.values():
        n = value["words"]
        value["source_ceiling"] = 1 if n <= 1000 else 2 if n <= 3000 else 2 + (n - 3000 + 1499) // 1500
    return {"findings": findings, "metrics": {
        "sar_contrast_sections": list(sections.values()),
        "sar_sentence_lengths": sentence_lengths,
        "sar_paragraph_lengths": paragraph_lengths,
        **structural_metrics(text),
    }}
