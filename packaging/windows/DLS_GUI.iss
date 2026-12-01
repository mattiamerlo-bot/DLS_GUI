; Inno Setup script of the DLS GUI Windows installer.
; Built by .github/workflows/release.yml, by hand:
;   iscc /DAppVersion=1.0.0 /DSourceDir=..\..\build\exe.win-amd64-3.12 /DOutputDir=..\..\dist packaging\windows\DLS_GUI.iss
;
; Installs for the current user only (no administrator rights), so the automatic update
; can run without UAC prompts. Command line options used by the updater:
;   /SILENT /SUPPRESSMSGBOXES /NORESTART /RELAUNCH=1
; /RELAUNCH=1 waits for DLS GUI to close and reopens it at the end of the installation.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef SourceDir
  #error SourceDir (folder of the cx_Freeze build) must be defined with /DSourceDir=...
#endif
#ifndef OutputDir
  #define OutputDir "."
#endif

#define AppName "DLS GUI"
#define AppExe "DLS_GUI.exe"
#define RunningMutex "DLS_GUI_Running_Mutex"

[Setup]
; Never change AppId: it identifies the installation that the updates replace
AppId={{CA737805-C502-4EFF-84FE-47BDA07E8D56}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=DLS GUI
AppPublisherURL=https://github.com/mattiamerlo-bot/DLS_GUI
AppSupportURL=https://github.com/mattiamerlo-bot/DLS_GUI/issues
AppUpdatesURL=https://github.com/mattiamerlo-bot/DLS_GUI/releases
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#OutputDir}
OutputBaseFilename=DLS_GUI-windows-x64-setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
CloseApplications=no
VersionInfoVersion={#AppVersion}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "italian"; MessagesFile: "compiler:Languages\Italian.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; Remove the libraries of the previous version (they change with every build)
Type: filesandordirs; Name: "{app}\lib"
Type: filesandordirs; Name: "{app}\share"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"
Name: "{group}\DLS GUI Manual"; Filename: "{app}\DLS GUI Manual.pdf"
Name: "{group}\{cm:UninstallProgram,{#AppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
Filename: "{app}\{#AppExe}"; Flags: nowait; Check: IsRelaunch

[Code]
function IsRelaunch: Boolean;
begin
  Result := ExpandConstant('{param:RELAUNCH|0}') = '1';
end;

{ Wait until DLS GUI is closed: its files cannot be replaced while it runs }
function WaitForApp(Seconds: Integer): Boolean;
var
  i: Integer;
begin
  i := 0;
  while CheckForMutexes('{#RunningMutex}') and (i < Seconds * 2) do
  begin
    Sleep(500);
    i := i + 1;
  end;
  Result := not CheckForMutexes('{#RunningMutex}');
end;

function AskToCloseApp(Silent: Boolean): Boolean;
begin
  Result := True;
  while CheckForMutexes('{#RunningMutex}') do
  begin
    if Silent then
    begin
      Result := False;
      Exit;
    end;
    if MsgBox('DLS GUI is running. Close it and click OK to continue.', mbInformation, MB_OKCANCEL) = IDCANCEL then
    begin
      Result := False;
      Exit;
    end;
  end;
end;

function InitializeSetup(): Boolean;
begin
  if IsRelaunch then
    WaitForApp(30);
  Result := WaitForApp(0) or AskToCloseApp(WizardSilent);
end;

function InitializeUninstall(): Boolean;
begin
  Result := WaitForApp(0) or AskToCloseApp(UninstallSilent);
end;
