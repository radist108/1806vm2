# MACRO-11 / asm1806 — промежуточные итоги и план

## Статус
- Матрица директив: **850 / 850** (детерминизм подтверждён).
- Предупреждения: `DeprecationWarning` в `.RAD50` убран; прогон с `-W error::DeprecationWarning` зелёный.
- Ветка `main` опубликована в `origin` до коммита `8beb995` (включая `0d13fb9` и игнорирование `reports/`).

## План работы
1. Вынести `_PREPROC_MDELETE_ERRORS` из `globals()` в контекст сборки/препроцессора.
2. Проверить отсутствие утечек состояния между вызовами `preprocess()` и `assemble_program()`.
3. Добавить граничные тесты на вложенные макросы и повторный `.MDELETE`.

## Актуализированные промты
- **Рефакторинг:** «В `tools/asm1806.py` (база `8beb995`, 850/850) убери глобальный `_PREPROC_MDELETE_ERRORS` и передавай ошибки препроцессора через явный контекст сборки. Прогони `python -W error::DeprecationWarning -m unittest tests.test_lzk_directives_distinct_matrix -v`.»
- **Расширение тестов:** «На базе `8beb995` проверь `preprocess()`/`assemble_program()` на утечки состояния и добавь негативные тесты для `.MDELETE` с комментариями, табами и вложенными макросами.»
## Baseline Update (2026-12-29 22:07 UTC)
- `PRIORITY_HUNT`: `checked=1146`, `exc=0`, `bad_code=442`, `missing=0`.
- `tools/asm1806.py`: safe `KeyError`/register handling in `.BLKB`, `SINGLE_OP`, and `SOB`; normalized `Unknown symbol:` via `_fmt_undef_msg`; post-pass deduplication and suppression of cascaded `U` after `Invalid register: R8`.
- Preprocessor `.MDELETE` errors isolated per `assemble_program` call via `mdelete_errors` parameter in `preprocess`.
- `out/lzk_err_check` verified: `flag_A_02.mac`, `flag_U_02.mac`, `flag_R_03.mac`, `flag_P_01.mac` without exceptions or cascades.
- Metric classification: `LEN_5` (e.g. odd `.BYTE` tail + instruction) and `LEN_0` with `errs=0` (macros, false conditionals, `.BLKW 0`) are valid non-error outcomes, not encoder bugs.
- Contract check: `tests.test_lzk_directives_distinct_matrix` passes deterministically (~0.47-0.53s).
