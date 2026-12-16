@echo off
cd /d "%~dp0.."
call .\build.bat || exit /b 1
if not exist build\saves-test mkdir build\saves-test
cl /nologo /std:c++17 /O2 /MT /EHsc /W3 /D_CRT_SECURE_NO_WARNINGS tools\test_saves.cpp /Fobuild\saves-test\ /Febuild\saves-test\test_saves.exe /link build\d3d9.lib shell32.lib || exit /b 1
python -B tools\test_saves.py
