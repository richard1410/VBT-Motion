; Instalador do Windows. Só para o usuário atual: não pede senha de administrador.
#ifndef Versao
  #define Versao "0"
#endif

[Setup]
AppId={{6E0C1B7A-3B7E-4B7C-9C55-5B1D7A5E2F41}
AppName=VBT-Motion
AppVersion={#Versao}
AppVerName=VBT-Motion {#Versao}
AppPublisher=richard1410
AppPublisherURL=https://github.com/richard1410/VBT-Motion
AppSupportURL=https://github.com/richard1410/VBT-Motion/issues
DefaultDirName={localappdata}\Programs\VBT-Motion
PrivilegesRequired=lowest
DisableWelcomePage=no
DisableDirPage=no
DisableProgramGroupPage=yes
ShowLanguageDialog=auto
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\..\saida
OutputBaseFilename=VBT-Motion-Setup
SetupIconFile=..\mocap.ico
UninstallDisplayIcon={app}\VBT-Motion.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern dark
WizardImageFile=figuras\lado.png
WizardSmallImageFile=figuras\canto.png

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Messages]
en.WelcomeLabel1=VBT-Motion
en.WelcomeLabel2=%nBody tracking with a webcam or your phone, for VRChat and other SteamVR games, VSeeFace, Warudo and Blender.%n%nFree and open source.
en.ClickNext=
en.WizardSelectDir=Install location
en.SelectDirDesc=
en.SelectDirLabel3=
en.SelectDirBrowseLabel=
en.WizardReady=Ready to install
en.ReadyLabel1=
en.ReadyLabel2a=
en.ReadyLabel2b=
en.WizardInstalling=Installing
en.InstallingLabel=
en.FinishedHeadingLabel=Installed
en.FinishedLabel=Plug in the camera and open VBT-Motion.
en.FinishedLabelNoIcons=Plug in the camera and open VBT-Motion.
en.ClickFinish=
en.ExitSetupTitle=Cancel setup
en.ExitSetupMessage=Nothing was installed yet. Cancel?
pt.WelcomeLabel1=VBT-Motion
pt.WelcomeLabel2=%nCaptura de movimento com webcam ou celular, para VRChat e outros jogos do SteamVR, VSeeFace, Warudo e Blender.%n%nGrátis e de código aberto.
pt.ClickNext=
pt.WizardSelectDir=Onde instalar
pt.SelectDirDesc=
pt.SelectDirLabel3=
pt.SelectDirBrowseLabel=
pt.WizardReady=Pronto para instalar
pt.ReadyLabel1=
pt.ReadyLabel2a=
pt.ReadyLabel2b=
pt.WizardInstalling=Instalando
pt.InstallingLabel=
pt.FinishedHeadingLabel=Instalado
pt.FinishedLabel=Ligue a câmera e abra o VBT-Motion.
pt.FinishedLabelNoIcons=Ligue a câmera e abra o VBT-Motion.
pt.ClickFinish=
pt.ExitSetupTitle=Cancelar a instalação
pt.ExitSetupMessage=Nada foi instalado ainda. Cancelar?

[CustomMessages]
en.MusicaLiga=Play music
en.MusicaDesliga=Stop music
en.Jeito=How do you play?
en.JeitoSub=You can change this later.
en.Jeito0=On the monitor, no headset
en.Jeito1=Phone in a VR Box
en.Jeito2=Headset connected to the PC
en.Jeito3=Quest on its own, no PC game
en.Jeito4=I don't play: VTubing, Blender and others
en.Extras=Install these too?
en.ExtrasSub=SteamVR games need them. Free, from other authors.
en.ExtrasTxt=
en.SteamVR=SteamVR, through Steam
en.VRto3D=VRto3D, virtual headset (3 MB)
en.VMT=VMT, virtual trackers and controllers (5 MB)
en.JaTem=installed
en.NaoPrecisa=not needed
en.Pasta=Download folder
en.PastaSub=Safe to delete after installing.
en.PastaTxt=
en.Baixando=Downloading
en.BaixandoSub=
en.Falhou=%1 could not be downloaded. Setup continues, and VBT-Motion has a button to download it later.%n%n%2
en.Festa=Installed. Click the cat to continue.
en.Resumo=Also:
en.AbreVRto3D=Install VRto3D now
en.AbreVMT=Install VMT now
en.AbreSteamVR=Install SteamVR now
en.AbreSteam=Download Steam (SteamVR is installed from it)
en.Depois=Install SteamVR first. Then open VBT-Motion to install the rest.
en.FimFalha=One download failed. VBT-Motion has a button to try again.
en.ApagaDados=Delete your settings, calibration and sounds too?
pt.MusicaLiga=Tocar música
pt.MusicaDesliga=Parar música
pt.Jeito=Como você joga?
pt.JeitoSub=Dá para trocar depois.
pt.Jeito0=No monitor, sem headset
pt.Jeito1=Celular no VR Box
pt.Jeito2=Headset ligado no PC
pt.Jeito3=Só o Quest, sem jogo no PC
pt.Jeito4=Não jogo: VTuber, Blender e outros
pt.Extras=Instalar também?
pt.ExtrasSub=Jogos do SteamVR precisam deles. Grátis, de outros autores.
pt.ExtrasTxt=
pt.SteamVR=SteamVR, pela Steam
pt.VRto3D=VRto3D, headset virtual (3 MB)
pt.VMT=VMT, trackers e controles virtuais (5 MB)
pt.JaTem=já instalado
pt.NaoPrecisa=não precisa
pt.Pasta=Pasta dos downloads
pt.PastaSub=Pode apagar depois de instalar.
pt.PastaTxt=
pt.Baixando=Baixando
pt.BaixandoSub=
pt.Falhou=O %1 não baixou. A instalação continua, e o VBT-Motion tem um botão para baixar depois.%n%n%2
pt.Festa=Instalado. Clique no gato para continuar.
pt.Resumo=Também:
pt.AbreVRto3D=Instalar o VRto3D agora
pt.AbreVMT=Instalar o VMT agora
pt.AbreSteamVR=Instalar o SteamVR agora
pt.AbreSteam=Baixar a Steam (o SteamVR é instalado por ela)
pt.Depois=Instale o SteamVR primeiro. Depois abra o VBT-Motion para instalar o resto.
pt.FimFalha=Um download falhou. O VBT-Motion tem um botão para tentar de novo.
pt.ApagaDados=Apagar também as configurações, a calibração e os sons?

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"; Check: JaInstalado

[Files]
Source: "musica.mp3"; Flags: dontcopy
Source: "figuras\gato*.png"; Flags: dontcopy
Source: "figuras\b*.png"; Excludes: "bravo.png"; Flags: dontcopy
Source: "figuras\c*.png"; Excludes: "canto.png"; Flags: dontcopy
Source: "figuras\bravo.png"; Flags: dontcopy
Source: "..\sons\certo.wav"; Flags: dontcopy
Source: "..\..\dist\VBT-Motion\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "..\..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\docs\AVISOS.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{tmp}\VRto3D-Installer.exe"; DestDir: "{code:PastaBaixados}"; Flags: external ignoreversion uninsneveruninstall; Check: Baixado('VRto3D-Installer.exe')
Source: "{tmp}\VMT-Setup.exe"; DestDir: "{code:PastaBaixados}"; Flags: external ignoreversion uninsneveruninstall; Check: Baixado('VMT-Setup.exe')

[Registry]
Root: HKCU; Subkey: "Software\VBT-Motion"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\VBT-Motion"; ValueType: dword; ValueName: "Jeito"; ValueData: "{code:QualJeito}"; Check: not WizardSilent
Root: HKCU; Subkey: "Software\VBT-Motion"; ValueType: string; ValueName: "Baixados"; ValueData: "{code:PastaBaixados}"; Check: AlgumBaixado

[Icons]
Name: "{autoprograms}\VBT-Motion"; Filename: "{app}\VBT-Motion.exe"
Name: "{autodesktop}\VBT-Motion"; Filename: "{app}\VBT-Motion.exe"; Check: QuerAtalho

[Run]
Filename: "https://store.steampowered.com/about/"; Description: "{cm:AbreSteam}"; Flags: postinstall shellexec nowait skipifsilent; Check: Quer(0) and not TemSteam
Filename: "steam://install/250820"; Description: "{cm:AbreSteamVR}"; Flags: postinstall shellexec nowait skipifsilent; Check: Quer(0) and TemSteam
Filename: "{code:PastaBaixados}\VRto3D-Installer.exe"; Description: "{cm:AbreVRto3D}"; Flags: postinstall shellexec waituntilterminated skipifsilent; Check: Baixado('VRto3D-Installer.exe') and TemSteamVR
Filename: "{app}\VBT-Motion.exe"; Parameters: "--instala-vmt"; Description: "{cm:AbreVMT}"; Flags: postinstall waituntilterminated skipifsilent; Check: Baixado('VMT-Setup.exe') and TemSteamVR
Filename: "{app}\VBT-Motion.exe"; Description: "{cm:LaunchProgram,VBT-Motion}"; Flags: nowait postinstall skipifsilent
Filename: "{app}\VBT-Motion.exe"; Flags: nowait; Check: Atualizando

[Code]
const
  { Quadros de cada animação, os mesmos de figuras.py }
  DANCAGATO = 75;
  CENA = 96;
  VOLTA = 31;
  FESTA = 16000;  { milissegundos que a tela de instalação dura, no mínimo }
  { Versões fixas e conferidas pela soma: um arquivo trocado no caminho não é aberto. }
  URL_VRTO3D = 'https://github.com/oneup03/VRto3D/releases/download/V5.1.0/VRto3D-Installer.exe';
  SHA_VRTO3D = '214a7856a43e2bd74421343293a62540c56a13ca2b55f443de64a6e09a2f25dc';
  URL_VMT = 'https://github.com/gpsnmeajp/VirtualMotionTracker/releases/download/v0.15/VirtualMotionTrackerSetup_0.15.exe';
  SHA_VMT = '3ea40d664c86ce9da45b9b855c98361efbdb30e327a44ebea18439b3dca09d13';

var
  Jeito, Extras: TInputOptionWizardPage;
  Pasta: TInputDirWizardPage;
  Baixa: TDownloadWizardPage;
  Gato: TBitmapImage;
  Quadros: array of TPngImage;
  Nomes: array of String;
  Musica: TNewButton;
  Atalho: TNewCheckBox;
  Toca, Anima, Falhou, Pula, Danca: Boolean;
  Quadro, Abertura, Desliza, Lugar, Sugerido: Integer;
  Comeco: Longword;

type
  TMsg = record
    Janela: HWND;
    Tipo, W: Longword;
    L: Longint;
    Hora: Longword;
    X, Y: Longint;
  end;

function GetTickCount: Longword; external 'GetTickCount@kernel32.dll stdcall';
function PeekMessage(var M: TMsg; Janela: HWND; De, Ate, Tira: Longword): Boolean; external 'PeekMessageW@user32.dll stdcall';
function TranslateMessage(var M: TMsg): Boolean; external 'TranslateMessage@user32.dll stdcall';
function DispatchMessage(var M: TMsg): Longint; external 'DispatchMessageW@user32.dll stdcall';
function SetTimer(hWnd, nIDEvent, uElapse, lpTimerFunc: Longword): Longword; external 'SetTimer@user32.dll stdcall';
function MCI(Comando: String; Resposta, Tamanho, Janela: Longword): Longword; external 'mciSendStringW@winmm.dll stdcall';
function PlaySound(Nome: String; Modulo, Modo: Longword): Boolean; external 'PlaySoundW@winmm.dll stdcall';
function Pergunta(Acao, Param: Longword; var Resposta: Longword; Ini: Longword): Boolean; external 'SystemParametersInfoW@user32.dll stdcall';
function CreateRectRgn(X1, Y1, X2, Y2: Integer): Longword; external 'CreateRectRgn@gdi32.dll stdcall';
function SetWindowRgn(Janela: HWND; Regiao: Longword; Redesenha: Boolean): Integer; external 'SetWindowRgn@user32.dll stdcall';

function GetWindowLong(Janela: HWND; Qual: Integer): Longint; external 'GetWindowLongW@user32.dll stdcall';
function SetWindowLong(Janela: HWND; Qual, Valor: Integer): Longint; external 'SetWindowLongW@user32.dll stdcall';

{ O Inno apaga a imagem na tela antes de desenhar a próxima, e a animação pisca. Assim (WS_EX_COMPOSITED) a página é montada na memória e só aparece pronta. }
procedure SemPiscar(Pagina: TWinControl);
begin
  SetWindowLong(Pagina.Handle, -20, GetWindowLong(Pagina.Handle, -20) or $02000000);
end;

function Sim(Acao: Longword; Padrao: Boolean): Boolean;
var
  R: Longword;
begin
  R := 0;
  if Pergunta(Acao, 0, R, 0) then
    Result := R <> 0
  else
    Result := Padrao;
end;

function PastaSteam: String;
begin
  Result := '';
  RegQueryStringValue(HKCU, 'Software\Valve\Steam', 'SteamPath', Result);
end;

function TemSteam: Boolean;
begin
  Result := PastaSteam <> '';
end;

function Conteudo(Arquivo: String): String;
var
  Txt: AnsiString;
begin
  Result := '';
  if LoadStringFromFile(Arquivo, Txt) then
    Result := Lowercase(String(Txt));
end;

function TemSteamVR: Boolean;
var
  V: Cardinal;
begin
  Result := (RegQueryDWordValue(HKCU, 'Software\Valve\Steam\Apps\250820', 'Installed', V) and (V = 1)) or FileExists(ExpandConstant('{localappdata}\openvr\openvrpaths.vrpath'));
end;

function JaTem(Qual: Integer): Boolean;
begin
  case Qual of
    0: Result := TemSteamVR;
    1: Result := FileExists(PastaSteam + '\config\vrto3d\default_config.json');
  else
    Result := Pos('vmt', Conteudo(ExpandConstant('{localappdata}\openvr\openvrpaths.vrpath'))) > 0;
  end;
end;

function Quer(Qual: Integer): Boolean;
begin
  Result := not WizardSilent and Extras.Values[Qual];
end;

function QuerAtalho: Boolean;
begin
  Result := Atalho.Checked;
end;

function JaInstalado: Boolean;
begin
  Result := FileExists(ExpandConstant('{app}\VBT-Motion.exe'));
end;

{ Foi o próprio programa que chamou: no fim ele abre de novo. }
function Atualizando: Boolean;
begin
  Result := ExpandConstant('{param:REABRE|0}') = '1';
end;

{ Soltar a câmera pode levar segundos: só troca os arquivos depois que o programa acabou de fechar. }
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  I: Integer;
begin
  Result := '';
  if Atualizando then
    for I := 1 to 150 do
      if CheckForMutexes('VBT-Motion') then
        Sleep(200);
end;

{ O programa lê isto na primeira vez que abre. }
function QualJeito(Param: String): String;
begin
  Result := IntToStr(Jeito.SelectedValueIndex);
end;

function PastaBaixados(Param: String): String;
begin
  Result := Pasta.Values[0];
end;

function Baixado(Nome: String): Boolean;
begin
  Result := FileExists(ExpandConstant('{tmp}\') + Nome);
end;

function AlgumBaixado: Boolean;
begin
  Result := Baixado('VRto3D-Installer.exe') or Baixado('VMT-Setup.exe');
end;

procedure Sugere;
var
  I: Integer;
  Nomes: array of String;
  Precisa: Boolean;
begin
  if Jeito.SelectedValueIndex = Sugerido then
    exit;
  Sugerido := Jeito.SelectedValueIndex;
  Nomes := [CustomMessage('SteamVR'), CustomMessage('VRto3D'), CustomMessage('VMT')];
  for I := 0 to 2 do begin
    Precisa := (Sugerido < 2) or ((Sugerido = 2) and (I <> 1));
    if JaTem(I) then
      Nomes[I] := Nomes[I] + ' (' + CustomMessage('JaTem') + ')'
    else if not Precisa then
      Nomes[I] := Nomes[I] + ' (' + CustomMessage('NaoPrecisa') + ')';
    Extras.CheckListBox.ItemCaption[I] := Nomes[I];
    Extras.Values[I] := Precisa and not JaTem(I);
  end;
end;

{ A janela liga e desliga como uma TV antiga: um risco no meio que abre até o tamanho todo. 0 = fechada, 20 = aberta. }
procedure TV(Quanto: Integer);
var
  L, A, MeioL, MeioA: Integer;
begin
  L := WizardForm.Width;
  A := WizardForm.Height;
  if Quanto >= 20 then
    SetWindowRgn(WizardForm.Handle, 0, True)
  else begin
    if Quanto <= 8 then begin
      MeioL := L * Quanto div 16;
      MeioA := 2;
    end else begin
      MeioL := L div 2;
      MeioA := A * (Quanto - 8) * (Quanto - 8) div 288 + 2;
    end;
    SetWindowRgn(WizardForm.Handle, CreateRectRgn(L div 2 - MeioL, A div 2 - MeioA, L div 2 + MeioL, A div 2 + MeioA), True);
  end;
end;

{ A janela abrindo e as páginas chegando de lado. }
procedure Abre(A, B, C, D: Longword);
begin
  if (Abertura < 20) and WizardForm.Visible then begin
    Abertura := Abertura + 1;
    TV(Abertura);
  end;
  if Desliza > 0 then begin
    Desliza := Desliza - 1;
    WizardForm.InnerNotebook.Left := Lugar + ScaleX(Desliza * Desliza);
  end;
end;

{ A música abaixa junto com a janela, em vez de cortar. }
procedure Fecha;
var
  I: Integer;
begin
  if Musica = nil then
    exit;
  Abertura := 20;
  for I := 19 downto 0 do begin
    MCI('setaudio musica volume to ' + IntToStr(I * 18), 0, 0, 0);
    if Anima then
      TV(I);
    WizardForm.Update;
    Sleep(22);
  end;
  MCI('close musica', 0, 0, 0);
  WizardForm.Hide;
end;

{ Cada quadro só é aberto quando chega a vez dele. }
function Imagem(Nome: String): TPngImage;
var
  I: Integer;
begin
  for I := 0 to GetArrayLength(Nomes) - 1 do
    if Nomes[I] = Nome then begin
      Result := Quadros[I];
      exit;
    end;
  Result := TPngImage.Create;
  Result.LoadFromFile(ExpandConstant('{tmp}\') + Nome);
  I := GetArrayLength(Nomes);
  SetArrayLength(Nomes, I + 1);
  SetArrayLength(Quadros, I + 1);
  Nomes[I] := Nome;
  Quadros[I] := Result;
end;

{ O boneco: a dança e a pose, trocando a cada 6 segundos. }
procedure Passo(A, B, C, D: Longword);
var
  T: Integer;
  Nome: String;
begin
  Quadro := Quadro + 1;
  T := Quadro mod CENA;
  if (Quadro div CENA) mod 2 = 0 then
    Nome := Format('b%.3d.png', [T mod VOLTA])
  else
    Nome := Format('c%.3d.png', [T]);
  if WizardForm.CurPageID = wpWelcome then
    WizardForm.WizardBitmapImage.PngImage := Imagem(Nome)
  else if WizardForm.CurPageID = wpFinished then
    WizardForm.WizardBitmapImage2.PngImage := Imagem(Nome);
  if Danca then
    Gato.PngImage := Imagem(Format('gato%.2d.png', [Quadro mod DANCAGATO]));
end;

procedure AoTocar(Sender: TObject);
begin
  Toca := not Toca;
  if Toca then begin
    MCI('play musica repeat', 0, 0, 0);
    Musica.Caption := CustomMessage('MusicaDesliga');
  end else begin
    MCI('pause musica', 0, 0, 0);
    Musica.Caption := CustomMessage('MusicaLiga');
  end;
end;

{ O gato dançando, no meio do pé da página. }
procedure PoeGato(Onde: TWinControl; Largura, Altura: Integer);
begin
  Gato.Parent := Onde;
  Gato.Left := (Largura - Gato.Width) div 2;
  Gato.Top := Altura - Gato.Height;
  SemPiscar(Onde);
  Gato.Visible := True;
  Danca := True;
end;

procedure AoPular(Sender: TObject);
begin
  Pula := True;
end;

procedure InitializeWizard;
var
  I: Integer;
begin
  Sugerido := -1;
  Jeito := CreateInputOptionPage(wpWelcome, CustomMessage('Jeito'), CustomMessage('JeitoSub'), '', True, False);
  for I := 0 to 4 do
    Jeito.Add(CustomMessage('Jeito' + IntToStr(I)));
  Jeito.SelectedValueIndex := 0;
  Extras := CreateInputOptionPage(wpSelectDir, CustomMessage('Extras'), CustomMessage('ExtrasSub'), CustomMessage('ExtrasTxt'), False, False);
  for I := 0 to 2 do
    Extras.Add('');
  Pasta := CreateInputDirPage(Extras.ID, CustomMessage('Pasta'), CustomMessage('PastaSub'), CustomMessage('PastaTxt'), False, 'VBT-Motion');
  Pasta.Add('');
  Pasta.Values[0] := GetPreviousData('Baixados', ExpandConstant('{%USERPROFILE}\Downloads\VBT-Motion'));
  Baixa := CreateDownloadPage(CustomMessage('Baixando'), CustomMessage('BaixandoSub'), nil);
  Baixa.ShowBaseNameInsteadOfUrl := True;
  Atalho := TNewCheckBox.Create(WizardForm);
  Atalho.Parent := WizardForm.SelectDirPage;
  Atalho.Left := WizardForm.DirEdit.Left;
  Atalho.Top := WizardForm.DirEdit.Top + WizardForm.DirEdit.Height + ScaleY(16);
  Atalho.Width := WizardForm.SelectDirPage.ClientWidth - Atalho.Left;
  Atalho.Height := ScaleY(20);
  Atalho.Caption := CustomMessage('CreateDesktopIcon');
  Atalho.Checked := GetPreviousData('Atalho', '1') = '1';
  if WizardSilent then
    exit;

  Anima := Sim($1042, True);  { respeita quem desligou as animações no Windows }
  Lugar := WizardForm.InnerNotebook.Left;
  ExtractTemporaryFiles('{tmp}\gato*.png');
  ExtractTemporaryFiles('{tmp}\b0*.png');
  ExtractTemporaryFiles('{tmp}\c0*.png');
  Gato := TBitmapImage.Create(WizardForm);
  Gato.Visible := False;
  Gato.Parent := WizardForm.InstallingPage;
  Gato.Stretch := True;
  Gato.Width := ScaleX(133);
  Gato.Height := ScaleY(154);
  Gato.OnClick := @AoPular;
  Gato.PngImage := Imagem('gato00.png');

  Musica := TNewButton.Create(WizardForm);
  Musica.Parent := WizardForm;
  Musica.Left := WizardForm.ClientWidth - WizardForm.CancelButton.Left - WizardForm.CancelButton.Width;
  Musica.Top := WizardForm.CancelButton.Top;
  Musica.Width := ScaleX(150);
  Musica.Height := WizardForm.CancelButton.Height;
  Musica.Anchors := [akLeft, akBottom];
  Musica.Caption := CustomMessage('MusicaLiga');
  Musica.OnClick := @AoTocar;
  ExtractTemporaryFile('musica.mp3');
  if MCI('open "' + ExpandConstant('{tmp}\musica.mp3') + '" type mpegvideo alias musica', 0, 0, 0) = 0 then begin
    MCI('setaudio musica volume to 350', 0, 0, 0);
    if not Sim($46, False) then  { com leitor de tela, começa em silêncio para não cobrir a voz }
      AoTocar(nil);
  end else
    Musica.Visible := False;

  if Anima then begin
    SemPiscar(WizardForm.WelcomePage);
    SemPiscar(WizardForm.FinishedPage);
    TV(0);
    SetTimer(0, 0, 18, CreateCallback(@Abre));
    SetTimer(0, 0, 62, CreateCallback(@Passo));
  end;
end;

procedure RegisterPreviousData(Chave: Integer);
begin
  SetPreviousData(Chave, 'Baixados', Pasta.Values[0]);
  if QuerAtalho then
    SetPreviousData(Chave, 'Atalho', '1')
  else
    SetPreviousData(Chave, 'Atalho', '0');
end;

function ShouldSkipPage(Pagina: Integer): Boolean;
begin
  Result := ((Pagina = Pasta.ID) and not Quer(1) and not Quer(2)) or ((Pagina = Extras.ID) and (Jeito.SelectedValueIndex > 2));
end;

function UpdateReadyMemo(Espaco, Linha, Usuario, Destino, Tipo, Partes, Grupo, Tarefas: String): String;
begin
  Result := Destino;
  if Quer(0) or Quer(1) or Quer(2) then begin
    Result := Result + Linha + Linha + CustomMessage('Resumo');
    if Quer(0) then Result := Result + Linha + Espaco + 'SteamVR';
    if Quer(1) then Result := Result + Linha + Espaco + 'VRto3D';
    if Quer(2) then Result := Result + Linha + Espaco + 'VMT';
    if Quer(1) or Quer(2) then Result := Result + Linha + Espaco + Pasta.Values[0];
  end;
end;

procedure BaixaUm(Nome, Url, Arquivo, Soma: String);
begin
  if Baixado(Arquivo) then
    exit;
  Baixa.Clear;
  Baixa.Add(Url, Arquivo, Soma);
  try
    Baixa.Download;
  except
    Falhou := True;
    DeleteFile(ExpandConstant('{tmp}\') + Arquivo);
    SuppressibleMsgBox(FmtMessage(CustomMessage('Falhou'), [Nome, GetExceptionMessage]), mbInformation, MB_OK, IDOK);
  end;
end;

function NextButtonClick(Pagina: Integer): Boolean;
begin
  Result := True;
  if Pagina = Jeito.ID then
    Sugere;
  if Pagina = wpFinished then
    Fecha;
  if (Pagina = wpReady) and (Quer(1) or Quer(2)) then begin
    Falhou := False;
    PoeGato(Baixa.Surface, Baixa.SurfaceWidth, Baixa.SurfaceHeight);
    Baixa.Show;
    try
      if Quer(1) then BaixaUm('VRto3D', URL_VRTO3D, 'VRto3D-Installer.exe', SHA_VRTO3D);
      if Quer(2) then BaixaUm('VMT', URL_VMT, 'VMT-Setup.exe', SHA_VMT);
    finally
      Baixa.Hide;
    end;
  end;
end;

procedure CurPageChanged(Pagina: Integer);
var
  Txt: String;
begin
  if WizardSilent then
    exit;
  if Anima and (Abertura >= 20) then
    Desliza := 8;
  if Pagina = wpInstalling then begin
    PoeGato(WizardForm.InstallingPage, WizardForm.InstallingPage.ClientWidth, WizardForm.InstallingPage.ClientHeight);
    Comeco := GetTickCount;
  end;
  if Pagina = wpFinished then begin
    Danca := False;
    Gato.Visible := False;
    ExtractTemporaryFile('certo.wav');
    PlaySound(ExpandConstant('{tmp}\certo.wav'), 0, $20003);
    Txt := '';
    if (Quer(1) or Quer(2)) and not TemSteamVR then
      Txt := CustomMessage('Depois');
    if Falhou then begin
      Txt := CustomMessage('FimFalha');
      ExtractTemporaryFile('bravo.png');
      Gato.PngImage := Imagem('bravo.png');
      Gato.Parent := WizardForm.FinishedPage;
      Gato.Top := WizardForm.FinishedPage.ClientHeight - Gato.Height;
      Gato.Visible := True;
      WizardForm.RunList.Height := Gato.Top - WizardForm.RunList.Top;  { senão a lista cobre o gato }
      Gato.Left := WizardForm.FinishedPage.ClientWidth - Gato.Width - ScaleX(20);
    end;
    if Txt <> '' then begin
      WizardForm.FinishedLabel.Caption := Txt;
      WizardForm.AdjustLabelHeight(WizardForm.FinishedLabel);
    end;
  end;
end;

{ Tudo já está instalado aqui: num PC rápido, a música toca mais um pouco antes de seguir. Clicar no gato pula. }
procedure CurStepChanged(Etapa: TSetupStep);
var
  M: TMsg;
begin
  if (Etapa <> ssPostInstall) or WizardSilent or not Anima or not Toca then
    exit;
  if GetTickCount - Comeco < FESTA then begin
    WizardForm.StatusLabel.Caption := CustomMessage('Festa');
    WizardForm.FilenameLabel.Caption := '';
  end;
  while (GetTickCount - Comeco < FESTA) and not Pula do begin
    while PeekMessage(M, 0, 0, 0, 1) do begin
      TranslateMessage(M);
      DispatchMessage(M);
    end;
    Sleep(8);
  end;
end;

procedure CancelButtonClick(Pagina: Integer; var Cancel, Confirm: Boolean);
begin
  if not Confirm then
    exit;
  Cancel := ExitSetupMsgBox;
  Confirm := False;
  if Cancel and (Pagina <> wpInstalling) then
    Fecha;
end;

procedure CurUninstallStepChanged(Etapa: TUninstallStep);
begin
  if (Etapa = usPostUninstall) and not UninstallSilent and DirExists(ExpandConstant('{localappdata}\VBT-Motion')) then
    if MsgBox(CustomMessage('ApagaDados'), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      DelTree(ExpandConstant('{localappdata}\VBT-Motion'), True, True, True);
end;
