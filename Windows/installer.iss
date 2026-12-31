[Setup]
AppId=AbookDNXS.Windows
AppName=Abook DNXS Upload Poster
AppVersion=2.01
DefaultDirName={localappdata}\AbookDNXS-Installer
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
WizardStyle=modern
OutputBaseFilename=Abook-DNXS-Setup-2.01
Compression=lzma2/fast

[Tasks]
Name: "upload"; Description: "Install optional Nyuu and ParPar upload tools"; Flags: unchecked

[Files]
Source: "payload\*"; DestDir: "{tmp}\AbookPayload"; Flags: recursesubdirs createallsubdirs deleteafterinstall
Source: "payload\Windows\uninstall.ps1"; DestDir: "{app}"

[UninstallRun]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\uninstall.ps1"" -AppOnly"; Flags: waituntilterminated

[Code]
procedure CurStepChanged(CurStep: TSetupStep);
var
  Params: String;
  ResultCode: Integer;
begin
  if CurStep = ssPostInstall then begin
    Params := '-NoProfile -ExecutionPolicy Bypass -File "' +
      ExpandConstant('{tmp}\AbookPayload\Windows\install.ps1') +
      '" -ArchiveDirectory "' + ExpandConstant('{tmp}\AbookPayload\archives') + '"';
    if WizardIsTaskSelected('upload') then
      Params := Params + ' -InstallUploadTools'
    else
      Params := Params + ' -SkipUploadTools';
    if not Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
      Params, '', SW_SHOWNORMAL, ewWaitUntilTerminated, ResultCode) then
      RaiseException('Could not start the Abook installer.');
    if ResultCode <> 0 then
      RaiseException('The Abook installer did not complete. Run Install Windows.cmd for diagnostics.');
  end;
end;
