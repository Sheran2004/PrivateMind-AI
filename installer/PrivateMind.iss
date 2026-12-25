[Setup]
AppId=PrivateMindAI
AppName=PrivateMind AI
AppVersion=0.2.0
AppPublisher=Mohammad Sheran Asgar
AppPublisherURL=https://github.com/Sheran2004/PrivateMind-AI
DefaultDirName={localappdata}\Programs\PrivateMind AI
DefaultGroupName=PrivateMind AI
PrivilegesRequired=lowest
OutputDir=..\dist\windows
OutputBaseFilename=PrivateMind-AI-Setup-v0.2.0
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayName=PrivateMind AI
SetupLogging=yes

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"

[Files]
Source: "Launch-PrivateMind.cmd"; DestDir: "{app}"; DestName: "Start-PrivateMind.cmd"; Flags: ignoreversion
Source: "..\backend\app\*.py"; DestDir: "{app}\backend\app"; Flags: ignoreversion recursesubdirs
Source: "..\backend\requirements.txt"; DestDir: "{app}\backend"; Flags: ignoreversion
Source: "..\scripts\initialize_vault.py"; DestDir: "{app}\scripts"; Flags: ignoreversion
Source: "..\scripts\manage_vault_backup.py"; DestDir: "{app}\scripts"; Flags: ignoreversion
Source: "..\desktop\dist\*"; DestDir: "{app}\desktop\dist"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\PrivateMind AI"; Filename: "{app}\Start-PrivateMind.cmd"; WorkingDir: "{app}"
Name: "{autodesktop}\PrivateMind AI"; Filename: "{app}\Start-PrivateMind.cmd"; WorkingDir: "{app}"; Tasks: desktopicon
Name: "{group}\Uninstall PrivateMind AI"; Filename: "{uninstallexe}"

[Run]
Filename: "{app}\Start-PrivateMind.cmd"; Description: "Launch PrivateMind AI"; Flags: postinstall shellexec nowait skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\.venv311"
