@echo off
cd /d "%~dp0.."
call .\build.bat || exit /b 1
python -B tools\ui_pack.py || exit /b 1
if not exist build\ui-test mkdir build\ui-test
cl /nologo /std:c++17 /O2 /MT /EHsc /W3 /D_CRT_SECURE_NO_WARNINGS tools\test_ui.cpp /Fobuild\ui-test\ /Febuild\ui-test\test_ui.exe user32.lib || exit /b 1
python -B tools\test_ui.py
