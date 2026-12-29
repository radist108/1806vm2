# ASM1806: исправления диагностики, корпус `macro_matrix` и живой раннер

Дата фиксации: 2026-12-29  
Репозиторий: `C:\1806VM2` (ветка `main`)

## Коммиты

1. **`1721b1c`** — `Fix .IFF conditionals, autodecrement scan, and U diagnostics`
   - Изменено файлов: `2` (`+20` / `-10` строк)
   - `tools/asm1806.py`
   - `tests/test_asm1806_functions.py`
2. **`39b04ff`** — `Add macro_matrix corpus and live test runner`
   - Добавлено файлов: `23` (`+528` строк)
   - `corpus/macro_matrix/manifest.json`
   - `corpus/macro_matrix/cases/*.asm` (20 кейсов: 15 `OK`, 5 `DIAG`)
   - `tools/gen_macro_corpus.py`
   - `tools/run_tests_live.py`

## Изменения в коде и тестах

- **Условная сборка (`.IFF` / `.ENDC`):**
  - В `tools/asm1806.py` скорректировано обновление состояния стека условий (`cond_stack`) для `.IFF` с учётом активности внешнего кадра.
  - Из счётчика глубины блоков `cond_depth` при финальной проверке исключены под-условия (`.IFT`, `.IFF`, `.IFTF`), чтобы корректные блоки (`08_if_cond_ok`, `10_nested_conditionals_ok`) не давали ложный `Unclosed .IF/.ENDC block`.
- **Автодекремент и пост-сканер (`14_addr_modes_ok`):**
  - Устранён ложный `Unknown symbol: -` при разборе операндов вида `-(R4)` (включая защиту в проверке токенов и фильтре диагностик).
- **Диагностика неопределённых символов (`U`):**
  - Перехват `KeyError` переведён в диагностику `flag: "U"` вместо падения `assemble_program`.
  - В `tests/test_asm1806_functions.py` обновлён `test_assemble_program_reports_unknown_symbol` под проверку `res["errors"]` с флагом `U` и `MISSING_SYM`.

## Новый тестовый контур

- **`corpus/macro_matrix/`** — матрица из 20 сценариев (макросы, параметры по умолчанию, локальные и вложенные макросы, `.REPT`, `.IRP`, `.IRPC`, условная сборка, системы счисления, выравнивание, прямые ссылки, режимы адресации, строки, диагностические кейсы).
- **`tools/gen_macro_corpus.py`** — генератор/сборщик корпуса `macro_matrix` и `manifest.json`.
- **`tools/run_tests_live.py`** — неблокирующий запуск `unittest` с пошаговым выводом статуса, процента и длительности.

## Результаты проверок

| Контур | Результат | Примечания |
| --- | --- | --- |
| `macro_matrix` | `20/20` (`15 OK`, `5 DIAG`) | `MISMATCHES: 0`, `EXC: 0` |
| `run_tests_live.py` | `36 OK, 0 FAIL, 0 ERROR, 0 SKIP` | Общее время `28.83s`; основной вклад — `test_macro_and_rept_error_cases_reported` (`28.51s`) |

## Следующие шаги

- Добавить в локальный/CI-прогон явную проверку `MISMATCHES == 0` для `corpus/macro_matrix`.
- При необходимости вынести `test_macro_and_rept_error_cases_reported` в отдельный медленный таргет или сократить повторные сборки.