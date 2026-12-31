# Манифест проекта 1806VM2

Актуальность этого списка проверяется на каждой контрольной точке (перед коммитом, перед `git push` и в составе `unittest`).

## Правила обновления
- При добавлении/удалении/переименовании значимого файла обновляйте этот документ в том же коммите.
- Поле **Статус** для проверяемых файлов: `required` (обязателен) или `optional` (допускается отсутствие).

## Ключевые файлы

| Путь | Роль / описание | Статус |
|---|---|---|
| `core/__init__.py` | Инициализация пакета `core` | required |
| `core/addr_1806.py` | Режимы адресации и разбор операндов 1806ВМ2 | required |
| `core/codegen_1806.py` | Кодогенерация 1806ВМ2, допуск директив `.GLOBL`/`.WEAK` и пустых меток | required |
| `core/diagnostics.py` | Формирование и нормализация диагностических сообщений | required |
| `core/expr_1806.py` | Вычисление выражений и констант ассемблера | required |
| `core/isa_1806.py` | Описание системы команд и кодировок 1806ВМ2 | required |
| `core/listing_1806.py` | Формирование, фильтрация и проверка листингов | optional |
| `core/pipeline_1806.py` | Основной конвейер сборки (`assemble_v2`), нормализация меток (`::`), трекинг секций (`.CSECT`/`.WEAK`) и сбор `globals`/`relocs` | required |
| `core/sections_1806.py` | ???????????????? ?????? ??????, ???????? ? ????????? (`AssemblyTracker`) | required |
| `core/sym_cond_1806.py` | Условная сборка и сбор символов/секций в конвейере `core` | required |
| `core/t58_compat.py` | Совместимость и нормализация метаданных T58 | required |
| `macros/macro_engine_1806.py` | Макропроцессор и раскрытие макросов с фиксированной точкой | optional |
| `sym_cond_1806.py` | Условная сборка и сбор `.EQU`-символов | optional |
| `tests/test_asm1806.py` | Основные тесты ассемблера 1806ВМ2 | required |
| `tests/test_asm1806_functions.py` | Модульные тесты функций ассемблера | required |
| `tests/test_asm1806_syntax_errors_100.py` | Набор тестов синтаксических ошибок (100 кейсов) | required |
| `tests/test_checkpoint_asm1806.py` | Контрольные тесты состояния ассемблера | required |
| `tests/test_core.py` | Базовые тесты ядра | required |
| `tests/test_corpus_curated.py` | Курируемые паритетные и регрессионные тесты корпуса (включая `15_csect_and_globals.mac`) | required |
| `tests/test_decoder.py` | Тесты декодера инструкций | required |
| `tests/test_disk_boot.py` | Тесты загрузки с диска | required |
| `tests/test_e2e_asm_boot_1806vm2.py` | Сквозные (E2E) тесты сборки и загрузки 1806ВМ2 | required |
| `tests/test_executor.py` | Тесты исполнителя инструкций | required |
| `tests/test_io.py` | Тесты ввода-вывода | required |
| `tests/test_lzk_directives_distinct_matrix.py` | Матричные тесты различий директив | required |
| `tests/test_lzk_directives_matrix.py` | Матричные тесты директив | required |
| `tests/test_macro11_parity.py` | Тесты паритета с MACRO-11 | required |
| `tests/test_manifest_sync.py` | Автопроверка актуальности этого манифеста на контрольных точках | required |
| `tests/test_runner.py` | Тесты раннера | required |
| `tests/test_smoke.py` | Дымовые тесты проекта | required |
| `tests/test_spec_80_chapters_complete.py` | Тесты полноты покрытия спецификации | required |