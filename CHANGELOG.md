## [0.2.1] ? 2026-12-28

### Fixed
- Macro expansion & escaping (`core/pipeline_1806.py`): wired `assemble_v2` to `expand_macros_v2` and added `_normalize_macro_arg_escapes` to strip residual `\PARAM` prefixes on expanded arguments without touching `;` comments.
- ORG directive normalization (`core/pipeline_1806.py`): added `_normalize_org_directives` to translate `ORG <expr>` into `. = <expr>` with RAM bounds checking (`0o047776`) prior to `_assemble_v2_base`.
- Block balance checks (`core/pipeline_1806.py`): added `_check_stray_block_enders` alongside `diagnostics.check_macro_internal_rept_balance` to reject stray/unmatched `.ENDM` and `.ENDR` directives (including `FUZZ-200`).
- Report & metadata sanitization (`core/pipeline_1806.py`): added `_strip_internal_markers` and recursive `_sanitize_obj_labels` in `_clean_output` to prevent `__MF_` and `__L_` symbol leaks in `symbols:` and metadata.

### Verified
- `MACRO_SUITE` (6/6/0), `EXTENDED_CASES` (11/0), `MACRO_SUITE_V2` (14/0), `GOLDEN_SUITE`, and `ci_check.ps1` pass; `SHA256SUMS.txt` regenerated.

﻿# Changelog

## [0.2.0] - 2026-12-27
### Fixed
- Предотвращено тихое маскирование незакрытых и вложенных `.MACRO`/`.REPT`-блоков в пайплайне `assemble_v2` (сквозной кейс `NESTED_MACRO_ERR` стабильно возвращает `ok=False` и `ASSEMBLE: FAIL`).
- Сохранён единый контракт диагностики без утечек внутренних меток в отчётах и метаданных.

### Added
- Сквозная проверка `NESTED_MACRO_ERR` и property/fuzz-инвариант баланса блоков в `build/macro_regression_suite_v2.py`.
- Единый скрипт проверок `scripts/ci_check.ps1` и пакетный манифест `pyproject.toml`.
## 7e07aaa (2026-12-29)
- tools/asm1806.py: именованные аргументы макросов, NARG, seq, изоляция n$ (__L{local_gen}_), $ в eval_expr, правки валидатора.
- reports/fuzz_listings_pdp11.py (вне git): разведены lbl_a/lbl_b, сужен unexpanded_macro_param_or_delimiter.
- Проверки: tests.test_asm1806 OK; fuzz_listings_pdp11.py 15/15.

### Будущие материалы и задачи
- Сверить ключи локальных меток в eval_expr (__LOCAL_ / LOC_ vs __L{local_gen}_) и границы local_gen.
- Определить политику для reports/ (.gitignore для логов/артефактов, отдельный коммит для скрипта при необходимости).
- Добавить регрессии на <...>, пустые именованные аргументы, == и заведомо неверные n$ (проверка флага U).
- Подготовить эталонные .lst/.obj выгрузки MACRO-11, дампы секций (.ASECT/.CSECT) и расширенный набор сидов.
