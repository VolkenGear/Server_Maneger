[Setup]
AppName=Painel Minecraft
AppVersion=1.0
DefaultDirName={localappdata}\Programs\PainelMinecraft
DefaultGroupName=Painel Minecraft
PrivilegesRequired=lowest
OutputBaseFilename=Instalar-PainelMinecraft
SetupIconFile=icone.ico
UninstallDisplayIcon={app}\PainelMinecraft.exe
Compression=lzma2
SolidCompression=yes

[Files]
Source: "dist\PainelMinecraft\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\Painel Minecraft"; Filename: "{app}\PainelMinecraft.exe"
Name: "{userdesktop}\Painel Minecraft"; Filename: "{app}\PainelMinecraft.exe"

[Run]
Filename: "{app}\PainelMinecraft.exe"; Description: "Abrir o Painel Minecraft"; Flags: postinstall nowait skipifsilent
