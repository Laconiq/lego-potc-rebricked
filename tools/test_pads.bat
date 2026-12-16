@echo off
cd /d "%~dp0.."
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvarsall.bat" x86 >nul || exit /b 1
set "sdk=build\SDL3-3.4.22"
cl /nologo /std:c++17 /utf-8 /O2 /MT /EHsc /W3 /I%sdk%\include tools\test_pads.cpp /Fobuild\ /Febuild\test_pads.exe %sdk%\lib\x86\SDL3.lib || exit /b 1
build\test_pads.exe
