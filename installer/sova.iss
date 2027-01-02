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
; No tick from an earlier setup: every download is chosen anew
UsePreviousTasks=no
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
Name: speech; Description: "Understand speech on this computer (0.7 GB)"; Flags: unchecked
Name: pictures; Description: "Answer questions about pictures and the screen on this computer (3.3 GB, and 2.1 GB for Ollama if it is missing)"; Flags: unchecked

[InstallDelete]
; An update leaves nothing of the earlier copy
Type: filesandordirs; Name: "{app}\python"

[Files]
Source: "{#Pack}\*"; DestDir: "{app}\python"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autodesktop}\SOVA"; Filename: "{app}\python\pythonw.exe"; Parameters: "-I -m sova.desk"; WorkingDir: "{app}"; IconFilename: "{app}\python\Lib\site-packages\sova\window\sova.ico"; Comment: "Speak or type, and approve on screen"
Name: "{autoprograms}\SOVA"; Filename: "{app}\python\pythonw.exe"; Parameters: "-I -m sova.desk"; WorkingDir: "{app}"; IconFilename: "{app}\python\Lib\site-packages\sova\window\sova.ico"; Comment: "Speak or type, and approve on screen"
Name: "{autoprograms}\Finish setting up SOVA"; Filename: "{app}\python\python.exe"; Parameters: "-I -m sova.fetch"; WorkingDir: "{app}"; IconFilename: "{app}\python\Lib\site-packages\sova\window\sova.ico"; Comment: "Choose what runs on this computer, and download it"

[Run]
Filename: "{app}\python\python.exe"; Parameters: "-I -m sova.fetch{code:Parts}"; WorkingDir: "{app}"; Description: "Download what you chose. You see each size and are asked first"; Flags: postinstall nowait skipifsilent; Check: Downloads
Filename: "{app}\python\pythonw.exe"; Parameters: "-I -m sova.desk"; WorkingDir: "{app}"; Description: "Open SOVA{code:ForKey}"; Flags: postinstall nowait skipifsilent; Check: not OnlyHere

[UninstallDelete]
Type: filesandordirs; Name: "{app}\python"
; Half a download of Ollama, up to 2.1 GB (PART in sova/fetch.py)
Type: filesandordirs; Name: "{%TEMP|{app}}\sova-setup"

[Messages]
FinishedLabel=SOVA is installed.%n%nTo understand requests it needs a key of your own for an online model, which you add in the SOVA window under Keys, or the model on this computer.%n%n"Finish setting up SOVA" in the Start menu downloads what should run on this computer, now or later.

[Code]
const
  Online = 0;
  Here = 1;
  Both = 2;
  Later = 3;

var
  Way: TInputOptionWizardPage;
  Keys: String;  // what became of the saved keys, for the last window of the removal

// No key is asked for here: a setup program can write what it is given into a log
procedure InitializeWizard;
begin
  Way := CreateInputOptionPage(wpWelcome, 'How should SOVA understand you?', 'You can change this at any time in SOVA.', 'Nothing has to be downloaded. SOVA asks before anything goes online.', True, False);
  Way.Add('Online, with a key of my own (no download, your requests go to the company you choose)');
  Way.Add('On this computer (2.5 GB, and 2.1 GB for Ollama if it is missing)');
  Way.Add('Both: online first, this computer when that does not answer');
  Way.Add('Decide later');
  Way.SelectedValueIndex := Later;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := (PageID = wpSelectTasks) and (Way.SelectedValueIndex = Later);
end;

function OnlyHere: Boolean;
begin
  Result := Way.SelectedValueIndex = Here;
end;

function ForKey(Param: String): String;
begin
  Result := '';
  if (Way.SelectedValueIndex = Online) or (Way.SelectedValueIndex = Both) then Result := ', to add your key under Keys';
end;

function Parts(Param: String): String;
begin
  Result := '';
  if Way.SelectedValueIndex = Later then exit;
  if Way.SelectedValueIndex <> Online then Result := ' --requests';
  if WizardIsTaskSelected('speech') then Result := Result + ' --speech';
  if WizardIsTaskSelected('pictures') then Result := Result + ' --pictures';
end;

function Downloads: Boolean;
begin
  Result := Parts('') <> '';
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

// 0: no key is left, 3: there are keys. Anything else: Python could not say (main in sova/keys.py)
function SavedKeys(What: String): Integer;
begin
  if not Exec(ExpandConstant('{app}\python\pythonw.exe'), '-I -m sova.keys ' + What, ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, Result) then Result := -1;
end;

// Before the files go, because Python is one of them. Without anybody to ask, the keys go too
procedure RemoveKeys;
var
  Where: String;
begin
  Where := 'You find them in Windows under Credential Manager, Windows Credentials. Their names start with "SOVA key: ".';
  if SavedKeys('any') = 0 then
    Keys := 'No key for an online model is saved.'
  else if not UninstallSilent and (SuppressibleMsgBox('Remove your saved keys for online models too?' #13#10#13#10 'They are kept in Windows, not in the folder of SOVA. The companies do not delete them: you can do that on their own pages.', mbConfirmation, MB_YESNO, IDYES) <> IDYES) then
    Keys := 'Your saved keys for online models are still there, as you chose. ' + Where
  else if SavedKeys('clear') = 0 then
    Keys := 'Your saved keys for online models are removed.'
  else
    Keys := 'Saved keys for online models could not be removed, or not all of them. ' + Where;
  Log(Keys);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then RemoveKeys;
  if (CurUninstallStep = usPostUninstall) and not UninstallSilent then
    MsgBox('SOVA is removed.' #13#10#13#10 + Keys + #13#10#13#10 'Your settings, history and undo list are still in ' + GetEnv('USERPROFILE') + '\.sova, and so are the sign-ins of SOVA''s browser and a file .env with a key, if you put one there. Delete that folder if you do not want them.' #13#10#13#10 'If you downloaded Ollama and its models, they are still there too, because other programs may use them. The speech model is in ' + GetEnv('USERPROFILE') + '\.cache\huggingface.', mbInformation, MB_OK);
end;
