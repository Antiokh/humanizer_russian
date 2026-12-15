#!/usr/bin/env python3
"""Deterministic source-specific checks, including real shared routing."""
from lint_sarycheva import review, RULES, ROOT
from library_runtime import run_libraries
from check import select_normalized
from review import run_review

def ids(text):
    return {r["rule_id"] for r in review(text)["findings"]}

def main():
    cases = [
        ("Это не просто услуга, а философия.", {"SAR-R02"}),
        ("Мы проверили отчёт. Это не ошибка, а поправка.", set()),
        ("Это не продукт, а мечта.\n\nЭто не сервис, а философия.", {"SAR-R02", "SAR-R03"}),
        ("Это не продукт, а мечта.\n\n## Раздел\n\nЭто не сервис, а философия.", {"SAR-R02"}),
        ("Это про свободу выбора.", {"SAR-R04"}),
        ("Этот рассказ — про лису.", set()),
        ("Честная оговорка. Проверили 12 сценариев.", {"SAR-R05"}),
        ("Хорошая новость быстро разошлась по городу.", set()),
        ("В нашем случае всё ясно.\n\nВ нашем случае есть нюанс.", {"SAR-R06"}),
        ("В нашем случае всё ясно.\n\nВ другом случае нужен тест.", set()),
        ("Как правило, это может в определённой степени помочь.", {"SAR-R07"}),
        ("Вероятно, завтра будет дождь.", set()),
        ("Надежда есть. Веры — нет.", set()),
        ("Проверив данные, мы нашли ошибку. Документы подписаны.", set()),
        ("# Честная оговорка.\n\n> Это про свободу.\n\n- Это про свободу.\n\n«Это про свободу».\n\n" + chr(96)*3 + "\nЭто про свободу.\n" + chr(96)*3, set()),
        ("---\ntitle: Честная оговорка.\n---\n\nЧестная оговорка. Проверили 12 сценариев.", {"SAR-R05"}),
        ("---\n\nЧестная оговорка. Проверили 12 сценариев.", {"SAR-R05"}),
        ("<!--\nЭто про свободу.\nЧестная оговорка. Проверили 12 сценариев.\n-->", set()),
        ("Он процитировал: «Начало цитаты.\n\nЭто про свободу.»", set()),
        ("Мы обсудили задачу. Это про свободу выбора.", {"SAR-R04"}),
        ("Мы проверили отчёт.\nЧестная оговорка. Проверили 12 сценариев.", {"SAR-R05"}),
        ("— Это про свободу выбора.", set()),
        ("Это про конкретный договор, который мы обсуждали.", {"SAR-R04"}),  # intentional use: REVIEW, not CHANGE
    ]
    for text, expected in cases:
        result = review(text)
        assert ids(text) == expected, (text, result, expected)
        assert all(x["verdict"] == "REVIEW" and x["automation_level"] == "EXTENDED_SOFT" for x in result["findings"]), result
    result = review("Первый текст.\n\nВторой текст.")
    assert result["metrics"]["sar_sentence_lengths"] == [2, 2], result
    assert result["metrics"]["sar_paragraph_lengths"] == [2, 2], result
    result = review("Это не продукт, а мечта.\n\n## Глава\n\nЭто не сервис, а философия.")
    assert [v["contrast_candidates"] for v in result["metrics"]["sar_contrast_sections"]] == [1, 1], result
    structural = review("# Заголовок\n\n### Раздел\n\n- **Начало**: текст\n- 📌 Дело\n\n[полное имя документа](https://example.org)")["metrics"]
    assert structural["sar_heading_levels"] == [1, 3], structural
    assert structural["sar_link_label_lengths"] == [3], structural
    assert structural["sar_markdown_list_items"] == 2 and structural["sar_bold_start_list_items"] == 1 and structural["sar_emoji_list_items"] == 1, structural
    assert review("Вот же пример. Ведь кто-то пришёл. Где-то ж была запись.")["metrics"]["sar_particle_surface_counts"] == {"ведь": 1, "вот": 1, "ж": 1, "же": 1}
    assert review("Кто-то пришёл. Вот это то-то.")["metrics"]["sar_hyphen_to_surface_tokens"] == 2
    assert review("<!-- вот же ведь -->\n\n«Вот же».\n\n" + chr(96)*3 + "\nведь вот\n" + chr(96)*3)["metrics"]["sar_particle_surface_counts"] == {"ведь": 0, "вот": 0, "ж": 0, "же": 0}
    assert review("<!--\n# Не заголовок\n- **Ложный список**\n[ложная ссылка](https://example.org)\n-->")["metrics"]["sar_heading_levels"] == []
    for rid, rule in RULES.items():
        file, section = rule["source_locator"].split("#", 1)
        source = ROOT / "libraries/ilyakhov/redaktura-skills" / file
        assert source.is_file(), (rid, file)
        assert any(line.lstrip("#").strip() == section for line in source.read_text(encoding="utf-8").splitlines() if line.startswith("#")), (rid, section)
        assert rule["positive_case"] and rule["natural_negative_control"] and rule["existing_overlap"], rid
        assert rule["automation_level"] in {"MODEL_ONLY", "EXTENDED_SOFT", "METRIC_ONLY"}, rid
    sample = "Честная оговорка. Проверили 12 сценариев."
    rows, metrics = run_libraries(sample)
    sar = [x for x in rows if x["rule_id"] == "SAR-R05"]
    assert len(sar) == 1 and sar[0]["reviewer_id"] == "ilyakhov", sar
    assert sar[0]["display_rule_ru"] == "оценочный анонс вместо содержания", sar
    assert "upstream/" not in sar[0]["reason"], sar
    assert sar[0]["source_namespace"] == "SAR" and sar[0]["source_locator"] == RULES["SAR-R05"]["source_locator"], sar
    assert not any(x["rule_id"].startswith("SAR-") for x in select_normalized(rows))
    assert any(x["rule_id"] == "SAR-R05" for x in select_normalized(rows, extended=True))
    assert "sar_paragraph_lengths" in metrics["ilyakhov"]
    board = run_review(sample, library_ids=["ilyakhov"])
    assert any(x["rule_id"] == "SAR-R05" and x["reviewer_id"] == "ilyakhov" for x in board["findings"]), board
    assert set(board["reviewers"]) == {"ilyakhov"}, board
    assert review("---\ntitle: x\n---\n\nЧестная оговорка. Проверили 12 сценариев.")["findings"][0]["line"] == 5
    assert review("Мы проверили отчёт.\nЧестная оговорка. Проверили 12 сценариев.")["findings"][0]["line"] == 2
    print(f"Sarycheva deterministic benchmark: {len(cases)} cases + metrics and shared routing OK")

if __name__ == "__main__":
    main()
