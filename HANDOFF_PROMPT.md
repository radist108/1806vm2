Ты работаешь над проектом `1806VM2` (ветка `main`, базовый коммит `7e07aaa`), цель - паритет
сборки и листингов с MACRO-11 для корпуса `lzk_master` и стабильный 15/15 прогон фаззера.

Контекст:
- В `tools/asm1806.py` реализованы именованные/позиционные параметры макросов, `NARG`, изоляция `seq`,
  скоупинг локальных меток `n$` через `__L{local_gen}_`, `$` в `eval_expr` и правки валидатора.
- В `reports/fuzz_listings_pdp11.py` разведены `lbl_a`/`lbl_b` и сужена проверка
  `unexpanded_macro_param_or_delimiter` (папка `reports/` пока не в git).

Правила работы:
- Всегда запускай команды без зависания пейджера (`git --no-pager ...`).
- Перед завершением задачи прогоняй оба контроля:
  `python -m unittest tests.test_asm1806 -v` и `python .\reports\fuzz_listings_pdp11.py`.
- Не смешивай правки ассемблера и артефакты/скрипты из `reports/` без явной проверки `.gitignore`.

## 2026-12-31 — 20k Gate Baseline (scripts/gate_20k.py)
- ASM GATE: 20000/20000 valid, err_by_kind={}, unexpanded=0.
- NEG GATE: ASM_ERR=2000, UNEXPECTED_OK=0.
- EMU 20K: 29.93s, unique_sigs=6, 0 TIMEOUT, 0 EXC:*, 0 FETCH_MISS.
- Fixes: _LABEL_RE (Cyrillic + '$' + XOR_STEP labels), gen_mass_corpus.py (.RADIX 8 literal '8' and buffer placement before START).
- Baseline: build/baselines/gate_20k_baseline.json.

## 2026-12-31 - 20k Gate Baseline
See docs/1806VM2_GATE_20K.md and build/baselines/gate_20k_baseline.json (20000/20000 valid, 2000/2000 neg ASM_ERR, 29.93s, unique_sigs=6).
