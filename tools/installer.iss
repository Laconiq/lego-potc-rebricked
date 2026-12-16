; Mod installer: the same files as the zips, laid out by tools/package.py.
; Compiled by package.py: ISCC /DVersion=x.y.z /DMod=<content of the mod zip> /DHd=<build\ui, the HD pack> /DOut=<output>
; The game is looked for in the Steam libraries. A foreign d3d9.dll (ReShade, another mod) is never overwritten.

#ifndef Version
  #error Run through tools/package.py
#endif

[Setup]
AppId={{6E0B2C47-5D1A-4E8B-9C3F-2A7D41B5E9C0}
AppName=LEGO POTC Rebricked
AppVersion={#Version}
AppVerName=Rebricked {#Version}
AppPublisher=Laconiq
DefaultDirName={code:GameDir}
DirExistsWarning=no
AppendDefaultDirName=no
DisableProgramGroupPage=yes
Uninstallable=yes
UninstallFilesDir={app}\remaster\uninstall
UninstallDisplayName=LEGO POTC Rebricked
OutputDir={#Out}
OutputBaseFilename=Rebricked-{#Version}-setup
Compression=lzma2/fast
SolidCompression=no
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"

[Messages]
SelectDirLabel3=Choose the game folder, the one that contains LEGOPirates.exe.
SelectDirBrowseLabel=The folder found in Steam is suggested. To choose another one, click Browse.

[Types]
Name: "full"; Description: "Mod and HD texture pack"
Name: "base"; Description: "Mod only"
Name: "custom"; Description: "Custom"; Flags: iscustom

[Components]
Name: "mod"; Description: "Rebricked (required)"; Types: full base custom; Flags: fixed
Name: "hd"; Description: "HD texture pack"; Types: full

[InstallDelete]
; An update replaces the shaders and the pack entirely: nothing of an older version remains. remaster.ini is kept.
Type: filesandordirs; Name: "{app}\remaster\shaders"
Type: filesandordirs; Name: "{app}\remaster\ui"; Components: hd

[Files]
Source: "{#Mod}\*"; DestDir: "{app}"; Components: mod; Flags: recursesubdirs ignoreversion
Source: "{#Hd}\*"; DestDir: "{app}\remaster\ui"; Components: hd; Flags: recursesubdirs ignoreversion

[UninstallDelete]
; Everything the mod created: settings, log, caches. The game's saves live elsewhere (%APPDATA%) and are not touched.
Type: filesandordirs; Name: "{app}\remaster"

[Code]
function HasGame(Dir: String): Boolean;
begin
  Result := (Dir <> '') and FileExists(AddBackslash(Dir) + 'LEGOPirates.exe');
end;

function FindIn(Library: String): String;
var
  F: TFindRec;
  Common: String;
begin
  Result := '';
  Common := AddBackslash(Library) + 'steamapps\common\';
  if FindFirst(Common + 'LEGO*Pirates*', F) then
  try
    repeat
      if HasGame(Common + F.Name) then begin Result := Common + F.Name; exit; end;
    until not FindNext(F);
  finally
    FindClose(F);
  end;
end;

{ Libraries from libraryfolders.vdf: lines "path"  "S:\\SteamLibrary". Steam's uninstall key can be stale. }
function GameDir(Param: String): String;
var
  Steam, Line, Path: String;
  Lines: TArrayOfString;
  I, Q: Integer;
begin
  Result := '';
  if RegQueryStringValue(HKCU, 'Software\Valve\Steam', 'SteamPath', Steam) then begin
    StringChangeEx(Steam, '/', '\', True);
    Result := FindIn(Steam);
    if (Result = '') and LoadStringsFromFile(AddBackslash(Steam) + 'steamapps\libraryfolders.vdf', Lines) then
      for I := 0 to GetArrayLength(Lines) - 1 do begin
        Line := Trim(Lines[I]);
        if Pos('"path"', Lowercase(Line)) <> 1 then continue;
        Path := Trim(Copy(Line, 7, Length(Line)));
        Q := Length(Path);
        if (Q < 2) or (Path[1] <> '"') or (Path[Q] <> '"') then continue;
        Path := Copy(Path, 2, Q - 2);
        StringChangeEx(Path, '\\', '\', True);
        Result := FindIn(Path);
        if Result <> '' then break;
      end;
  end;
  if (Result = '') and RegQueryStringValue(HKLM, 'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\Steam App 311770', 'InstallLocation', Path) and HasGame(Path) then
    Result := Path;
  if Result = '' then Result := ExpandConstant('{autopf}\Steam\steamapps\common\LEGO Pirates of the Caribbean The Video Game');
end;

{ Our DLL carries the mod's name; any other d3d9.dll belongs to someone else. }
function ForeignDll(Dir: String): Boolean;
var
  Data: AnsiString;
begin
  Result := False;
  if not FileExists(AddBackslash(Dir) + 'd3d9.dll') then exit;
  Result := not LoadStringFromFile(AddBackslash(Dir) + 'd3d9.dll', Data) or (Pos('Rebricked', Data) = 0);
end;

function Problem(Dir: String): String;
begin
  Result := '';
  if not HasGame(Dir) then
    Result := 'LEGOPirates.exe is not in this folder. Choose the game folder.'
  else if ForeignDll(Dir) then
    Result := 'This folder already contains a d3d9.dll that is not Rebricked''s (often ReShade or another mod). ' +
              'Rebricked cannot work alongside it. To install Rebricked, move or rename that file, then try again. ' +
              'It has not been modified.';
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  Why: String;
begin
  Result := True;
  if CurPageID <> wpSelectDir then exit;
  Why := Problem(WizardDirValue);
  if Why <> '' then begin SuppressibleMsgBox(Why, mbError, MB_OK, IDOK); Result := False; end;  { /SUPPRESSMSGBOXES: no box left open in a silent install }
end;

{ Safety net for silent installs (/SILENT, /VERYSILENT): the folder page is not shown. }
function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := Problem(ExpandConstant('{app}'));
end;
