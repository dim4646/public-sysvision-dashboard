; Inno Setup script for the SysVision Windows installer.
; Built automatically by .github/workflows/windows-installer.yml for every GitHub release.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{6F3C2A1E-9B4D-4E7A-8C21-5D0F3B7A9E11}
AppName=SysVision
AppVersion={#AppVersion}
AppVerName=SysVision {#AppVersion}
AppPublisher=dim4646
AppPublisherURL=https://github.com/dim4646/public-sysvision-dashboard
AppSupportURL=https://github.com/dim4646/public-sysvision-dashboard/issues
AppUpdatesURL=https://github.com/dim4646/public-sysvision-dashboard/releases
DefaultDirName={localappdata}\Programs\SysVision
DefaultGroupName=SysVision
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=SysVision-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=force
RestartApplications=no
UninstallDisplayIcon={app}\SysVision.exe
LicenseFile=..\LICENSE

[Tasks]
Name: "autostart"; Description: "Start SysVision automatically when I sign in (recommended, keeps history and alerts running)"
Name: "desktopicon"; Description: "Create a desktop shortcut"

[Files]
Source: "..\dist\SysVision\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\config.example.json"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\SysVision"; Filename: "{app}\SysVision.exe"
Name: "{group}\Uninstall SysVision"; Filename: "{uninstallexe}"
Name: "{autodesktop}\SysVision"; Filename: "{app}\SysVision.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "SysVision"; \
  ValueData: """{app}\SysVision.exe"" --no-browser"; Tasks: autostart; Flags: uninsdeletevalue

[Run]
; Start SysVision after installing or updating (also after a silent update).
Filename: "{app}\SysVision.exe"; Description: "Open SysVision now"; Flags: nowait postinstall

[UninstallRun]
Filename: "{cmd}"; Parameters: "/C taskkill /F /IM SysVision.exe"; Flags: runhidden; RunOnceId: "StopSysVision"
