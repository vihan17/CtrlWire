; PocketPad Windows installer
; Build with: powershell -ExecutionPolicy Bypass -File tools\build_installer.ps1

#define ProjectRoot "D:\pocketpad"
#define AppDist "D:\pocketpad\dist\PocketPad"
#define AppVersion "0.2.0"

[Setup]
AppId={{F64C0C5E-8A4B-4939-AA0F-4F5647EC9D03}
AppName=PocketPad
AppVersion={#AppVersion}
AppVerName=PocketPad {#AppVersion}
AppPublisher=PocketPad
DefaultDirName=D:\PocketPadApp
DefaultGroupName=PocketPad
DisableProgramGroupPage=yes
AllowNoIcons=yes
LicenseFile={#ProjectRoot}\LICENSE
OutputDir={#ProjectRoot}\release
OutputBaseFilename=PocketPad-Setup
SetupIconFile={#ProjectRoot}\assets\pocketpad.ico
UninstallDisplayIcon={app}\PocketPad.exe
UninstallDisplayName=PocketPad
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
CloseApplications=yes
RestartApplications=no
UsePreviousAppDir=yes
UsePreviousTasks=yes
ChangesAssociations=no
VersionInfoVersion=0.2.0.0
VersionInfoCompany=PocketPad
VersionInfoDescription=PocketPad Setup
VersionInfoProductName=PocketPad
VersionInfoProductVersion=0.2.0.0

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"; Flags: checkedonce
Name: "vigembus"; Description: "Install the ViGEmBus virtual controller driver (recommended)"; GroupDescription: "Driver:"; Flags: checkedonce; Check: not ViGEmBusInstalled

[Files]
Source: "{#AppDist}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "PocketPad.log"
Source: "{#ProjectRoot}\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#ProjectRoot}\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\PocketPad"; Filename: "{app}\PocketPad.exe"; WorkingDir: "{app}"; Comment: "Phone gamepad over Wi-Fi"
Name: "{group}\Uninstall PocketPad"; Filename: "{uninstallexe}"
Name: "{autodesktop}\PocketPad"; Filename: "{app}\PocketPad.exe"; WorkingDir: "{app}"; Tasks: desktopicon; Comment: "Phone gamepad over Wi-Fi"

[Run]
Filename: "{sys}\msiexec.exe"; Parameters: "/i ""{app}\_internal\vgamepad\win\vigem\install\x64\ViGEmBusSetup_x64.msi"" /qb /norestart"; StatusMsg: "Installing the ViGEmBus virtual controller driver..."; Flags: waituntilterminated; Tasks: vigembus; Check: not ViGEmBusInstalled
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""PocketPad_8090"""; StatusMsg: "Configuring Windows Firewall..."; Flags: runhidden waituntilterminated
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""PocketPad_8090"" dir=in action=allow protocol=TCP localport=8090 profile=any"; StatusMsg: "Allowing PocketPad through Windows Firewall..."; Flags: runhidden waituntilterminated
Filename: "{app}\PocketPad.exe"; Description: "Launch PocketPad"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent; Check: not IsPort8090InUse

[UninstallRun]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""PocketPad_8090"""; Flags: runhidden waituntilterminated; RunOnceId: "RemovePocketPadFirewallRule"

[UninstallDelete]
Type: files; Name: "{app}\PocketPad.log"

[Code]
var
  ViGEmBusWasInstalled: Boolean;

function ViGEmBusInstalled: Boolean;
begin
  Result := RegKeyExists(HKLM, 'SYSTEM\CurrentControlSet\Services\ViGEmBus');
end;

function IsPort8090InUse: Boolean;
var
  TempFile: String;
  ResultCode: Integer;
  Lines: TArrayOfString;
begin
  Result := False;
  TempFile := ExpandConstant('{tmp}\pocketpad-port-check.txt');
  if FileExists(TempFile) then
    DeleteFile(TempFile);
  Exec(ExpandConstant('{cmd}'),
    '/c netstat -ano -p tcp | findstr /C:"LISTENING" | findstr /C:":8090 " > "' + TempFile + '"',
    '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  if FileExists(TempFile) then
  begin
    if LoadStringsFromFile(TempFile, Lines) then
      Result := GetArrayLength(Lines) > 0;
    DeleteFile(TempFile);
  end;
end;

procedure InitializeWizard;
begin
  ViGEmBusWasInstalled := ViGEmBusInstalled;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID = wpFinished then
  begin
    if (not ViGEmBusWasInstalled) and WizardIsTaskSelected('vigembus') then
      WizardForm.FinishedLabel.Caption := WizardForm.FinishedLabel.Caption + #13#10#13#10 +
        'If you just installed ViGEmBus, reboot Windows before playing.';
    if IsPort8090InUse then
      WizardForm.FinishedLabel.Caption := WizardForm.FinishedLabel.Caption + #13#10#13#10 +
        'PocketPad is already running. Close the old PocketPad window before launching the new install.';
  end;
end;
