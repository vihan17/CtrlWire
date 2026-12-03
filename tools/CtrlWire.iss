; CtrlWire Windows installer
; Build with: powershell -ExecutionPolicy Bypass -File tools\build_installer.ps1

#define ProjectRoot ".."
#define AppDist "..\dist\CtrlWire"
#define AppVersion "0.2.0"

[Setup]
AppId={{8BCB667F-547F-4D8B-BF44-EF6029FFB057}
AppName=CtrlWire
AppVersion={#AppVersion}
AppVerName=CtrlWire {#AppVersion}
AppPublisher=CtrlWire
DefaultDirName={code:GetDefaultDir}
DefaultGroupName=CtrlWire
DisableProgramGroupPage=yes
AllowNoIcons=yes
LicenseFile={#ProjectRoot}\LICENSE
OutputDir={#ProjectRoot}\release
OutputBaseFilename=CtrlWire-Setup
SetupIconFile={#ProjectRoot}\assets\ctrlwire.ico
UninstallDisplayIcon={app}\CtrlWire.exe
UninstallDisplayName=CtrlWire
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
VersionInfoCompany=CtrlWire
VersionInfoDescription=CtrlWire Setup
VersionInfoProductName=CtrlWire
VersionInfoProductVersion=0.2.0.0

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"; Flags: checkedonce
Name: "vigembus"; Description: "Install the ViGEmBus virtual controller driver (recommended)"; GroupDescription: "Driver:"; Flags: checkedonce; Check: not ViGEmBusInstalled

[Files]
Source: "{#AppDist}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "CtrlWire.log"
Source: "{#ProjectRoot}\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#ProjectRoot}\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\CtrlWire"; Filename: "{app}\CtrlWire.exe"; WorkingDir: "{app}"; Comment: "Phone gamepad over Wi-Fi"
Name: "{group}\Uninstall CtrlWire"; Filename: "{uninstallexe}"
Name: "{autodesktop}\CtrlWire"; Filename: "{app}\CtrlWire.exe"; WorkingDir: "{app}"; Tasks: desktopicon; Comment: "Phone gamepad over Wi-Fi"

[Run]
Filename: "{sys}\msiexec.exe"; Parameters: "/i ""{app}\_internal\vgamepad\win\vigem\install\x64\ViGEmBusSetup_x64.msi"" /qb /norestart"; StatusMsg: "Installing the ViGEmBus virtual controller driver..."; Flags: waituntilterminated; Tasks: vigembus; Check: not ViGEmBusInstalled
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""CtrlWire_8090"""; StatusMsg: "Configuring Windows Firewall..."; Flags: runhidden waituntilterminated
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""CtrlWire_8090"" dir=in action=allow protocol=TCP localport=8090 profile=any"; StatusMsg: "Allowing CtrlWire through Windows Firewall..."; Flags: runhidden waituntilterminated
Filename: "{app}\CtrlWire.exe"; Description: "Launch CtrlWire"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent; Check: not IsPort8090InUse

[UninstallRun]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""CtrlWire_8090"""; Flags: runhidden waituntilterminated; RunOnceId: "RemoveCtrlWireFirewallRule"

[UninstallDelete]
Type: files; Name: "{app}\CtrlWire.log"

[Code]
var
  ViGEmBusWasInstalled: Boolean;

function GetDefaultDir(Param: String): String;
begin
  if DirExists('D:\') then
    Result := 'D:\CtrlWireApp'
  else
    Result := ExpandConstant('{autopf}\CtrlWire');
end;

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
  TempFile := ExpandConstant('{tmp}\ctrlwire-port-check.txt');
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
        'Another app is already using port 8090. Close it before launching the new install.';
  end;
end;
