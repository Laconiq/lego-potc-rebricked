@echo off
cd /d "%~dp0"
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvarsall.bat" x86 >nul
if not exist build mkdir build
rem Numero de build : nombre de commits, ou 0 sans git. "build.bat release" : version publiee, affichee sans lui.
set BUILD=0
for /f %%n in ('git rev-list --count HEAD 2^>nul') do set BUILD=%%n
set DEFS=/DBUILD=%BUILD%
if /i "%~1"=="release" set DEFS=%DEFS% /DRELEASE
cl /nologo %DEFS% /std:c++17 /utf-8 /O2 /MT /EHsc /W3 /D_CRT_SECURE_NO_WARNINGS /LD src\d3d9.cpp /Fobuild\ /Febuild\d3d9.dll /link /DEF:src\d3d9.def user32.lib
