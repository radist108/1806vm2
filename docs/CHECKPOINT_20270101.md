# Контрольная точка — 1806ВМ2 (2027-01-01)

## Статус
- Канонический эмулятор: `emu/emu_1806.py` (~32 КБ); корневые шимы перенесены в `_backups_asm`.
- Быстрый гейт `test_crc_suite.py`: зелёный при `PYTHONPATH=C:\1806VM2`.
- `scripts/run_corpus4.py`: пути привязаны к `ROOT`, отсутствующие фикстуры (`fixtures_mmio_irq_corpus.mac`, `fixtures_macro_corpus.mac`, `fixtures_xor_eis_corpus.mac`) явно помечаются как `SKIP`.
- `scripts/gate_20k.py`: `corpus_dir` привязан к `ROOT` (`build/mass_corpus_v2`).
- Массовый гейт (`tools/gen_mass_corpus.py`, seed `20261230`): `valid_ok=20000/20000`, `err_by_kind={}`, `unexpanded=0`, `NEG GATE: {'ASM_ERR': 2000}`, эмуляция `31.54s`, `unique_sigs=6`.

## Заметки и предупреждения
- `ERR: empty corpus` (код `2` в `scripts/gate_20k.py`, строка 35) — штатный выход при пустом/отсутствующем `build/mass_corpus_v2`.
- `ODD_WORD_WRITE` / `CODE_OVERWRITE` в части кейсов (`v_00090_eis.mac`, `v_05286_eis.mac`) требуют отдельной проверки: артефакт генератора или поведение стека/выравнивания.

## План работ
1. Зафиксировать итог повторного прогона `gate_20k.py`.
2. Проверить `v_05286_eis.mac` и `v_00090_eis.mac` на предмет `CODE_OVERWRITE` и `SP_MIN`.
3. Удалить временные бэкапы `*.bak_*` и при необходимости очистить `build/mass_corpus_v2`.
4. Использовать `test_crc_suite.py` как быстрый гейт, `gate_20k.py` — по требованию.
- `test_crc_suite.py` ?? `emu/emu_1806.py`: ??????? (`84` ????, `463` ?????, `SP_MIN=000776`), ????????????? ?????????????? `PC_ALIGN_*` ??? ???????????? `PC`.
- `tools/gen_mass_corpus.py`: `MOV #4000, SP` ??????? ?? `CORE_OPS`, ? `valid`-??????? `eis` ?????? `-(R2)`/`@-(R2)` ? ????????? ?????? ? `SP` (???????? ?? 400 ???????: 69 EIS, 0 extra SP writes, 0 autodecrement).
