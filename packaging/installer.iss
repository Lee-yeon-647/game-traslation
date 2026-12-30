#define AppName "게임 화면 번역"
#define ExeName "GameTranslation.exe"

[Setup]
AppId={{8E1C5B0E-6E2B-4B57-9C43-2C9E7A3D51F4}
AppName={#AppName}
AppVersion=0.3.0
LicenseFile=EULA.txt
DefaultDirName={autopf}\GameTranslation
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#OutputDir}
OutputBaseFilename=GameTranslation-Setup-0.3.0
Compression=lzma2
SolidCompression=yes
UninstallDisplayIcon={app}\{#ExeName}

[Languages]
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[Files]
Source: "{#AppDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#ExeName}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#ExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#ExeName}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
begin
  if (CurUninstallStep <> usPostUninstall) or UninstallSilent then
    exit;
  DataDir := GetEnv('USERPROFILE') + '\.game-translation';
  if not DirExists(DataDir) then
    exit;
  if MsgBox('내려받은 모델(약 1.1GB)과 설정, 저장한 파파고 키도 지울까요?', mbConfirmation,
            MB_YESNO or MB_DEFBUTTON2) = IDYES then
  begin
    DelTree(DataDir + '\models', True, True, True);
    DeleteFile(DataDir + '\settings.json');
    DeleteFile(DataDir + '\papago.bin');
    DeleteFile(DataDir + '\papago.bin.part');
    RemoveDir(DataDir);
  end;
end;
