@echo off
chcp 65001 >nul
set "PYTHONIOENCODING=utf-8"
cd /d C:\1806VM2
set "TMP_LOG=%TEMP%\1806_clip.log"
set "TMP_PY=%TEMP%\diag_1806.py"

del /q "%TMP_PY%" 2>nul
>> "%TMP_PY%" echo import sys, inspect
>> "%TMP_PY%" echo from pathlib import Path
>> "%TMP_PY%" echo sys.path.insert(0, r'C:\1806VM2')
>> "%TMP_PY%" echo import macro11_compat as m
>> "%TMP_PY%" echo print('=== PREPROCESS_MACRO11 SRC ===')
>> "%TMP_PY%" echo print(inspect.getsource(m.preprocess_macro11))
>> "%TMP_PY%" echo p_lines = Path('core/pipeline_1806.py').read_text(encoding='utf-8', errors='replace').splitlines()
>> "%TMP_PY%" echo print('=== PIPELINE 528..565 ===')
>> "%TMP_PY%" echo for i in range(527, min(len(p_lines), 565)):
>> "%TMP_PY%" echo     print(f'{i+1}: {p_lines[i]}')

python -B -u "%TMP_PY%" > "%TMP_LOG%" 2>&1
type "%TMP_LOG%"
powershell -NoProfile -Sta -Command "$p='%TMP_LOG%'; if ((Test-Path $p) -and ((Get-Item $p).Length -gt 0)) { Get-Content -Raw -Encoding UTF8 $p | Set-Clipboard; Write-Host '[COPIED TO CLIPBOARD]' } else { Write-Host '[EMPTY LOG - NOT COPIED]' }"
cmd /k
