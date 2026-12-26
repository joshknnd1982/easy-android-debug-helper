; Installer for Easy Android Debug Helper by Josh Kennedy (Inno Setup 6.3 or newer).
; ISCC.exe /DAppVersion=1.0.0 /DBuilds=<folder with x64, x86 and arm64> /DOut=<folder> release\installer.iss
;
; - One installer holds the three builds and installs the one that fits the PC.
; - No administrator rights are needed. The first window lets the person choose all users.
; - Uninstalling removes the whole program folder and the downloaded Android tools. Settings stay unless the person says yes.

#ifndef AppVersion
  #error AppVersion is missing
#endif
#ifndef Builds
  #error Builds is missing
#endif
#ifndef Out
  #define Out Builds
#endif
#define Name "Easy Android Debug Helper"
#define Exe "EasyAndroidDebugHelper.exe"
#define Repo "https://github.com/joshknnd1982/easy-android-debug-helper"

[Setup]
; Never change this GUID: a newer version finds the older one by it.
AppId={{B3D0C7E4-52A9-4F1B-9E66-7A1C48D25F90}
AppName={#Name}
AppVersion={#AppVersion}
AppVerName={#Name} {#AppVersion}
AppPublisher=Josh Kennedy
AppPublisherURL={#Repo}
AppSupportURL={#Repo}/issues
AppUpdatesURL={#Repo}/releases/latest
VersionInfoVersion={#AppVersion}
VersionInfoDescription={#Name} setup
VersionInfoCopyright=Copyright (c) 2026 Josh Kennedy
DefaultDirName={autopf}\{#Name}
DefaultGroupName={#Name}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog commandline
ArchitecturesInstallIn64BitMode=x64compatible or arm64
MinVersion=10.0
OutputDir={#Out}
OutputBaseFilename=EasyAndroidDebugHelper-{#AppVersion}-setup
Compression=lzma2/ultra64
SolidCompression=yes
LicenseFile=..\LICENSE
SetupIconFile=..\eadh\assets\app.ico
UninstallDisplayName={#Name}
UninstallDisplayIcon={app}\{#Exe}
CloseApplications=yes
RestartApplications=no
ShowLanguageDialog=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#Builds}\arm64\EasyAndroidDebugHelper\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion uninsrestartdelete; Check: IsArm64
Source: "{#Builds}\x64\EasyAndroidDebugHelper\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion uninsrestartdelete; Check: IsX64OS
Source: "{#Builds}\x86\EasyAndroidDebugHelper\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion uninsrestartdelete; Check: IsX86OS

[Icons]
; The working folder is never the program folder, so that nothing keeps the program folder in use.
Name: "{group}\{#Name}"; Filename: "{app}\{#Exe}"; WorkingDir: "{userdocs}"
Name: "{group}\Android speech rescue"; Filename: "{app}\{#Exe}"; Parameters: "--rescue-speech"; WorkingDir: "{userdocs}"; Comment: "Brings speech back on a silent Android device as soon as it is connected"
Name: "{group}\{#Name} read me"; Filename: "{win}\notepad.exe"; Parameters: """{app}\README.md"""; WorkingDir: "{userdocs}"
Name: "{group}\{#Name} changelog, what is new"; Filename: "{win}\notepad.exe"; Parameters: """{app}\CHANGELOG.md"""; WorkingDir: "{userdocs}"
Name: "{group}\Uninstall {#Name}"; Filename: "{uninstallexe}"; WorkingDir: "{userdocs}"
Name: "{autodesktop}\{#Name}"; Filename: "{app}\{#Exe}"; WorkingDir: "{userdocs}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#Exe}"; Description: "Start {#Name} now"; WorkingDir: "{userdocs}"; Flags: nowait postinstall skipifsilent runasoriginaluser

[UninstallDelete]
Type: filesandordirs; Name: "{app}"

[Code]
// The uninstaller removes the whole program folder. So the program may only go into a folder of its own.
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Found: TFindRec;
  Folder: String;
begin
  Result := '';
  Folder := ExpandConstant('{app}');
  if FileExists(Folder + '\{#Exe}') or DirExists(Folder + '\_internal') then Exit;
  if FindFirst(Folder + '\*', Found) then
  try
    repeat
      if (Found.Name <> '.') and (Found.Name <> '..') then
      begin
        Result := 'The folder ' + Folder + ' already holds other files. Please go back and choose an empty or new folder.';
        Exit;
      end;
    until not FindNext(Found);
  finally
    FindClose(Found);
  end;
end;

// Silent uninstall keeps the settings, unless the command line has /DELETEUSERDATA=1.
function WantsDeleteUserData: Boolean;
var
  I: Integer;
begin
  Result := False;
  for I := 1 to ParamCount do
    if CompareText(ParamStr(I), '/DELETEUSERDATA=1') = 0 then Result := True;
end;

function PowerShellExe: String;
begin
  if IsWin64 then
    Result := ExpandConstant('{sysnative}\WindowsPowerShell\v1.0\powershell.exe')
  else
    Result := ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe');
end;

// Stops only programs that were started from this folder, and never the uninstaller itself.
procedure StopProgramsFrom(Folder: String);
var
  ResultCode: Integer;
begin
  Folder := RemoveBackslash(Folder);
  if not DirExists(Folder) then Exit;
  StringChangeEx(Folder, '''', '''''', True);
  Exec(PowerShellExe,
    '-NoProfile -NonInteractive -ExecutionPolicy Bypass -Command "Get-Process | Where-Object { $_.Path -and $_.ProcessName -notlike ''unins*'' -and $_.Path.StartsWith(''' +
    Folder + '\'', [System.StringComparison]::OrdinalIgnoreCase) } | Stop-Process -Force"',
    '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
end;

procedure RemoveFolderWithRetries(Folder: String);
var
  I: Integer;
begin
  for I := 1 to 20 do
  begin
    if not DirExists(Folder) then Exit;
    DelTree(Folder, True, True, True);
    if not DirExists(Folder) then Exit;
    Sleep(500);
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
  DoDelete: Boolean;
begin
  DataDir := ExpandConstant('{localappdata}\EasyAndroidDebugHelper');
  if CurUninstallStep = usUninstall then
  begin
    StopProgramsFrom(ExpandConstant('{app}'));
    StopProgramsFrom(DataDir + '\platform-tools');
    Sleep(800);
    Exit;
  end;
  if CurUninstallStep <> usPostUninstall then Exit;
  RemoveFolderWithRetries(ExpandConstant('{app}'));
  RemoveFolderWithRetries(DataDir + '\platform-tools');
  if not DirExists(DataDir) then Exit;
  DoDelete := WantsDeleteUserData;
  if (not DoDelete) and (not UninstallSilent) then
    DoDelete := MsgBox('Also delete your settings and the log?' + #13#10 + #13#10 +
      'They are in ' + DataDir + #13#10 + #13#10 +
      'Choose No to keep them, if you may install {#Name} again.',
      mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES;
  if DoDelete then
    RemoveFolderWithRetries(DataDir);
end;
