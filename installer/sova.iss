; Makes SOVA-Setup.exe. installer/build.py starts this and says where the packed copy is: /DPack=... /DVersion=...
[Setup]
; Never change AppId: Windows finds the earlier SOVA by it
AppId={{6E0C2F0B-6B0B-4C39-9C52-6C1B5B1C7D45}
AppName=SOVA
AppVersion={#Version}
AppPublisher=Dhruv Patel
; For this Windows account only, so no administrator password
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\SOVA
; Always the same folder, because removing SOVA deletes what is in it
DisableDirPage=yes
UsePreviousAppDir=no
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.19041
OutputBaseFilename=SOVA-Setup
SetupIconFile={#Pack}\Lib\site-packages\sova\window\sova.ico
UninstallDisplayIcon={app}\python\Lib\site-packages\sova\window\sova.ico
WizardStyle=modern
Compression=lzma2/normal
SolidCompression=yes
LZMANumBlockThreads=1
; The exact times stay, in every time zone: SOVA builds its window program again when it looks older than its sources
TimeStampRounding=0
TimeStampsInUTC=yes

[Tasks]
Name: speech; Description: "Understand speech (0.7 GB). Without it you can only type to SOVA"
Name: pictures; Description: "Answer questions about pictures and the screen (3.3 GB)"; Flags: unchecked

[InstallDelete]
; An update leaves nothing of the earlier copy
Type: filesandordirs; Name: "{app}\python"

[Files]
Source: "{#Pack}\*"; DestDir: "{app}\python"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autodesktop}\SOVA"; Filename: "{app}\python\pythonw.exe"; Parameters: "-I -m sova.desk"; WorkingDir: "{app}"; IconFilename: "{app}\python\Lib\site-packages\sova\window\sova.ico"; Comment: "Speak or type, and approve on screen"
Name: "{autoprograms}\SOVA"; Filename: "{app}\python\pythonw.exe"; Parameters: "-I -m sova.desk"; WorkingDir: "{app}"; IconFilename: "{app}\python\Lib\site-packages\sova\window\sova.ico"; Comment: "Speak or type, and approve on screen"
Name: "{autoprograms}\Finish setting up SOVA"; Filename: "{app}\python\python.exe"; Parameters: "-I -m sova.fetch{code:Parts}"; WorkingDir: "{app}"; IconFilename: "{app}\python\Lib\site-packages\sova\window\sova.ico"; Comment: "Download what SOVA still needs"

[Run]
Filename: "{app}\python\python.exe"; Parameters: "-I -m sova.fetch{code:Parts}"; WorkingDir: "{app}"; Description: "Download the models now. You see each size and are asked first"; Flags: postinstall nowait skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\python"
; Half a download of Ollama, up to 2.1 GB (PART in sova/fetch.py)
Type: filesandordirs; Name: "{%TEMP|{app}}\sova-setup"

[Messages]
FinishedLabel=SOVA is installed. It still needs its models, 2.5 GB or more. Without them it cannot understand a request.%n%nLater you can start this from "Finish setting up SOVA" in the Start menu.

[Code]
function Parts(Param: String): String;
begin
  Result := '';
  if WizardIsTaskSelected('speech') then Result := Result + ' --speech';
  if WizardIsTaskSelected('pictures') then Result := Result + ' --pictures';
end;

// Windows lets nobody write to this file while SOVA or its download window runs. Half of SOVA would stay, or an update would mix two versions
function StillOpen: Boolean;
var
  Name: String;
begin
  Name := ExpandConstant('{app}\python\python312.dll');
  Result := False;
  if FileExists(Name) then
  try
    TFileStream.Create(Name, fmOpenReadWrite).Free;
  except
    Result := True;
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if StillOpen then Result := 'SOVA is still open. Right-click its icon near the clock and choose "Quit SOVA", close its download window too, then start this setup again.';
end;

function InitializeUninstall: Boolean;
begin
  Result := True;
  while Result and StillOpen do
    Result := SuppressibleMsgBox('SOVA is still open. Right-click its icon near the clock and choose "Quit SOVA", and close its download window too. Then choose Retry.', mbError, MB_RETRYCANCEL, IDCANCEL) = IDRETRY;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if (CurUninstallStep = usPostUninstall) and not UninstallSilent then
    MsgBox('SOVA is removed.' #13#10#13#10 'Your settings, history and undo list are still in ' + GetEnv('USERPROFILE') + '\.sova, and so are the sign-ins of SOVA''s browser and a Gemini key, if you put one there. Delete that folder if you do not want them.' #13#10#13#10 'Ollama and its models are still there too, because other programs may use them. The speech model is in ' + GetEnv('USERPROFILE') + '\.cache\huggingface.', mbInformation, MB_OK);
end;
