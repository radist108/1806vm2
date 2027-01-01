
## Тестовые программы

Набор тестовых программ хранится в каталоге `tests/programs/` в виде `.txt`-файлов:

- `01_macro_rept_bom.txt` — макрос с вложенным `.REPT` и проверкой UTF-8 BOM.
- `02_irp_basic.txt` — раскрытие `.IRP` и подстановка параметров.
- `03_radix_expr.txt` — константы, выражения и проверка восьмеричного режима.

Пример запуска через CLI:

    $env:PYTHONUTF8 = "1"
    $env:PYTHONPATH = "."
    python asm1806.py tests\programs\01_macro_rept_bom.txt --no-strict-octal -o expanded.txt

## Контрольная точка 2027-01-01
См. [CHECKPOINT_20270101.md](docs/CHECKPOINT_20270101.md) — эмулятор консолидирован в emu/emu_1806.py, гейт 20k подтверждён.
