# Checkpoint: asm1806.py (2026-12-29_03-56)

## Metrics: lzk_master (5794)
- OK: 4418 (76.2%)
- EXC: 748 (12.9%)
- ASM_ERR: 344 (5.9%)
- BAD_CODE: 284 (4.9%)

## Checks
- tests.test_asm1806: OK
- tests.test_checkpoint_asm1806: OK
- fuzz_listings_pdp11.py (101,202,303): 15/15 OK
- backups: none

## Resume prompt
~~~text
Контрольная точка по C:\1806VM2 (tools/asm1806.py):
- Корпус lzk_master (5794): OK=4418 (76.2%), EXC=748, ASM_ERR=344, BAD_CODE=284.
- Проверки: tests.test_asm1806 OK; tests.test_checkpoint_asm1806 OK (включая fuzz 15/15); int(..., 8) ушёл из топ-15 (остаток <= 5).
- Сделано: убран ord(bytes[0]) баг; (Rn)/@(Rn) и валидация R\d+; no-op для .PAGE/.NLIST/.LIST/.IDENT/.SBTTL/.TITLE; кавычки и одиночный символ в .WORD/.BYTE (вынесен _extract_quoted_bytes); сохранена совместимость expand_body с макро-фикстурами; сохранён отчёт в reports\checkpoints\LATEST_CHECKPOINT.md и тест в tests\test_checkpoint_asm1806.py.
- Остановились: рост BAD_CODE (+16, напр. LZK-640 LEN_3, LZK-108 LEN_5); в топе EXC лидирует Bad expression (79); в корпусе много нецелевых мнемоник (ПУСК, —, ЧПТ, JMP).
- Обязательная проверка при продолжении:
  python -m unittest tests.test_asm1806 tests.test_checkpoint_asm1806 -v
- Следующий шаг: проверить критерии BAD_CODE в reports\run_corpus_audit.py и разобрать LZK-428.asm / LZK-1127.asm (Bad expression) без заглушек в parse_number.
~~~

## Git status -s
M tools/asm1806.py
?? _find_hits.py
?? reports/checkpoints/
?? reports/corpus_audit/
?? reports/fuzz_listings_hard/
?? tests/test_checkpoint_asm1806.py

## Git diff --stat
tools/asm1806.py | 242 +++++++++++++++++++++++++++++++++++++++++++++++--------
 1 file changed, 208 insertions(+), 34 deletions(-)
