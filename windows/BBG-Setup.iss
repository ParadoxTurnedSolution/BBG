; BBG-Setup.exe: the one-click Windows installer. Built by the CI's Windows
; job with Inno Setup 6:
;     iscc /DSourceDir=<BBG's files> /DAppVersion=<version> windows\BBG-Setup.iss
;
; It carries BBG's files (about 1 MB), shows a welcome page and the licences
; (accepting them accepts Meta's SAM License for the model), unpacks BBG to a
; temporary folder and runs install.ps1 from there in a visible window: the
; same installer as the README's PowerShell line, which copies BBG to
; %LOCALAPPDATA%\Programs\BBG, installs Python and the libraries, adds the
; shortcuts and the Settings > Apps entry (with BBG's own uninstaller), and
; downloads the model. No administrator rights are needed. This program
; leaves nothing of its own behind (Uninstallable=no).

#ifndef SourceDir
  #define SourceDir "..\build\BBG-main"
#endif
#ifndef AppVersion
  #define AppVersion "0.1.0"
#endif

[Setup]
AppName=BBG
AppVersion={#AppVersion}
AppVerName=BBG {#AppVersion}
AppPublisher=BBG
AppCopyright=BBG is open source (Apache-2.0). The SAM 3 model is Meta's, under the SAM License.
VersionInfoDescription=BBG (Background Be Gone) setup
CreateAppDir=no
Uninstallable=no
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
DisableProgramGroupPage=yes
LicenseFile=setup-licence.txt
OutputDir=..\dist
OutputBaseFilename=BBG-Setup
SetupIconFile=BBG.ico
WizardStyle=modern
Compression=lzma2
SolidCompression=yes

[Messages]
WelcomeLabel2=This installs BBG, which removes the background from videos.%n%nIt takes 10 to 20 minutes and downloads about 7 GB (Python, PyTorch for your graphics card, and Meta's SAM 3 model). A window shows its progress.%n%nClose BBG first if it is open.
ReadyLabel2a=Click Install. A PowerShell window opens and shows each step; leave it open until it says BBG is installed.
FinishedHeadingLabel=BBG is installed
FinishedLabelNoIcons=BBG is opening. From now on, open it from the Start menu or the Desktop.

[Files]
Source: "{#SourceDir}\*"; DestDir: "{tmp}\BBG-main"; Flags: recursesubdirs createallsubdirs ignoreversion

[Code]
var
  Failed: Boolean;

procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
  Params: String;
begin
  if CurStep <> ssPostInstall then
    exit;
  Params := '-NoProfile -ExecutionPolicy Bypass -File "' + ExpandConstant('{tmp}\BBG-main\install.ps1') +
            '" -AcceptModelLicence';
  if not WizardSilent then
    Params := Params + ' -FromSetup';
  WizardForm.StatusLabel.Caption := 'Installing BBG. The PowerShell window shows each step (10 to 20 minutes)...';
  if not Exec('powershell.exe', Params, ExpandConstant('{tmp}\BBG-main'), SW_SHOW, ewWaitUntilTerminated, ResultCode)
     or (ResultCode <> 0) then
  begin
    Failed := True;
    if not WizardSilent then
      MsgBox('BBG wasn''t installed. The PowerShell window said why.' + #13#10 + #13#10 +
             'Once that is sorted out, run BBG-Setup again.', mbError, MB_OK);
  end;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if (CurPageID = wpFinished) and Failed then
  begin
    WizardForm.FinishedHeadingLabel.Caption := 'BBG wasn''t installed';
    WizardForm.FinishedLabel.Caption := 'The PowerShell window said why. Run BBG-Setup again once that is sorted out.';
  end;
end;

function GetCustomSetupExitCode: Integer;
begin
  if Failed then
    Result := 1
  else
    Result := 0;
end;
