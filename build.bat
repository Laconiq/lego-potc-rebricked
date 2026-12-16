@echo off
cd /d "%~dp0"
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvarsall.bat" x86 >nul
if not exist build mkdir build
cl /nologo /std:c++17 /utf-8 /O2 /MT /EHsc /W3 /D_CRT_SECURE_NO_WARNINGS /LD src\d3d9.cpp /Fobuild\ /Febuild\d3d9.dll /link /DEF:src\d3d9.def user32.lib
