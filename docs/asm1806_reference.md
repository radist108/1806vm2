# Справочник макроассемблера `asm1806` (К1806ВМ2 / MACRO-11)

## Поддержанные возможности (`asm1806_universal.py`)

- **Макросы и циклы:** `.MACRO`/`.ENDM`, `.MDELETE`, `.REPT`/`.ENDR`, `.IRP`/`.ENDR`, `.IRPC`/`.ENDR`, параметры по умолчанию, ключевые аргументы (`name=value`), оператор конкатенации `'`, локальные метки вида `LABEL?`.
- **Локальные метки и символы:** числовые локальные метки `1$`..`99$` с учётом `.ENABL LSB`/`.DSABL LSB`, `.WEAK`, `.GLOBL`, присваивания `=` и `==`.
- **Секции:** `.ASECT` (`.ABS.`), `.SAVE`, `.RESTORE`, счётчик адреса `.`.
- **Данные и форматы:** `.WORD`, `.BYTE`, `.BLKB`, `.BLKW`, `.RAD50`, `.PACKED`, `.ODD`, `.EVEN`, `.RADIX`.
- **Условная ассемблея:** `.IF`, `.IFDF`, `.IFNDF`, `.IFT`, `.IFF`, `.IFTF`, `.ENDC`, `.IIF`.
- **Диагностика и листинг:** `.ERROR` (`E`), `.PRINT` (`P`), `.REM`, `.CROSS`/`.NOCROSS`, `.ENABL`/`.DSABL` (`ABS`, `AMA`, `CDR`, `CRF`, `FPT`, `GBL`, `LC`, `LCM`, `LSB`, `MCL`, `PNC`, `REG`), расширенные `.LIST`/`.NLIST` (`SEQ`, `LOC`, `BIN`, `BEX`, `SRC`, `COM`, `MD`, `MC`, `ME`, `MEB`, `CND`, `LD`, `TTM`, `SYM`) и счётчик уровня листинга.