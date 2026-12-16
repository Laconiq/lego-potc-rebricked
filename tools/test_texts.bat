@echo off
cd /d "%~dp0.."
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvarsall.bat" x86 >nul
if not exist build\texts-test mkdir build\texts-test
cl /nologo /std:c++17 /utf-8 /O2 /MT /EHsc /W3 tools\test_texts.cpp /Fobuild\texts-test\ /Febuild\texts-test\test_texts.exe || exit /b 1
python -B tools\test_texts.py
