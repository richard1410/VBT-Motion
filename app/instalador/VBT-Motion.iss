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
en.WelcomeLabel1=Hi! Let's get you moving
en.WelcomeLabel2=%nYour webcam becomes the mocap suit.%n%nVRChat, other SteamVR games, VSeeFace, Warudo, Blender: you move, they follow.%n%nIt's free, and your video never leaves this PC.
en.ClickNext=
en.WizardSelectDir=Where do I put it?
en.SelectDirDesc=This spot is fine, but it's your PC.
en.SelectDirLabel3=
en.SelectDirBrowseLabel=
en.WizardReady=Ready?
en.ReadyLabel1=Last look before we go.
en.ReadyLabel2a=Click Install and turn the sound up.
en.ReadyLabel2b=Click Install and turn the sound up.
en.WizardInstalling=Installing
en.InstallingLabel=Enjoy the show.
en.FinishedHeadingLabel=Done! You can stretch now
en.FinishedLabel=Plug in the camera and make some room.
en.FinishedLabelNoIcons=Plug in the camera and make some room.
en.ClickFinish=
en.ExitSetupTitle=Leaving already?
en.ExitSetupMessage=Nothing was installed yet. Leave anyway?
pt.WelcomeLabel1=Oi! Bora se mexer
pt.WelcomeLabel2=%nSua webcam vira a roupa de captura.%n%nVRChat, outros jogos do SteamVR, VSeeFace, Warudo, Blender: você se mexe, eles acompanham.%n%nÉ grátis, e o seu vídeo não sai deste PC.
pt.ClickNext=
pt.WizardSelectDir=Onde eu coloco?
pt.SelectDirDesc=Aqui já tá bom, mas o PC é seu.
pt.SelectDirLabel3=
pt.SelectDirBrowseLabel=
pt.WizardReady=Pronto?
pt.ReadyLabel1=Última olhada antes de ir.
pt.ReadyLabel2a=Clique em Instalar e aumente o som.
pt.ReadyLabel2b=Clique em Instalar e aumente o som.
pt.WizardInstalling=Instalando
pt.InstallingLabel=Aproveite o show.
pt.FinishedHeadingLabel=Prontinho! Pode alongar
pt.FinishedLabel=Ligue a câmera e abra um espaço na sala.
pt.FinishedLabelNoIcons=Ligue a câmera e abra um espaço na sala.
pt.ClickFinish=
pt.ExitSetupTitle=Já vai?
pt.ExitSetupMessage=Ainda não instalei nada. Sair mesmo assim?

[CustomMessages]
en.MusicaLiga=Play music
en.MusicaDesliga=Stop music
en.Jeito=So, how do you play?
en.JeitoSub=The app opens ready for it. You can switch anytime.
en.Jeito0=On my monitor, no headset
en.Jeito1=Phone in a VR Box
en.Jeito2=Headset plugged into the PC
en.Jeito3=Just a Quest, no PC game
en.Jeito4=Not playing: VTubing, Blender and so on
en.Extras=Bring these along?
en.ExtrasSub=They connect your body to the game. All free.
en.ExtrasTxt=
en.SteamVR=SteamVR, through Steam
en.VRto3D=VRto3D, a headset made of software (3 MB)
en.VMT=VMT, your virtual hands and feet (5 MB)
en.JaTem=got it already
en.NaoPrecisa=you won't need it
en.Pasta=Where do the downloads go?
en.PastaSub=You can delete them once everything runs.
en.PastaTxt=
en.Baixando=Downloading
en.BaixandoSub=Straight from whoever made them.
en.Falhou=%1 didn't download. No drama: VBT-Motion installs anyway and has a button to get it later.%n%n%2
en.Festa=All installed. They just want to finish the dance.
en.FestaPula=In a hurry? Click them.
en.Resumo=Coming along:
en.AbreVRto3D=Install VRto3D now
en.AbreVMT=Install VMT now
en.AbreSteamVR=Install SteamVR now
en.AbreSteam=Get Steam first, SteamVR lives there
en.Depois=SteamVR goes first. Once it's in, open VBT-Motion and it picks up the rest from there.
en.FimFalha=One download got away. There's a button in the app to try again.
en.ApagaDados=Throw away your settings, calibration and sounds too?%n%nKeep them if you might come back.
pt.MusicaLiga=Ligar a música
pt.MusicaDesliga=Desligar a música
pt.Jeito=E aí, como você joga?
pt.JeitoSub=O programa já abre do seu jeito. Dá pra trocar quando quiser.
pt.Jeito0=No monitor, sem headset
pt.Jeito1=Celular no VR Box
pt.Jeito2=Headset ligado no PC
pt.Jeito3=Só o Quest, sem jogo no PC
pt.Jeito4=Não é pra jogar: VTuber, Blender e afins
pt.Extras=Levo estes junto?
pt.ExtrasSub=São eles que ligam o seu corpo ao jogo. Tudo grátis.
pt.ExtrasTxt=
pt.SteamVR=SteamVR, pela Steam
pt.VRto3D=VRto3D, um headset de mentira (3 MB)
pt.VMT=VMT, suas mãos e pés virtuais (5 MB)
pt.JaTem=você já tem
pt.NaoPrecisa=nem precisa
pt.Pasta=Onde guardo os downloads?
pt.PastaSub=Quando tudo estiver rodando, pode apagar.
pt.PastaTxt=
pt.Baixando=Baixando
pt.BaixandoSub=Direto de quem fez.
pt.Falhou=O %1 não baixou. Sem drama: o VBT-Motion instala mesmo assim e tem um botão pra pegar depois.%n%n%2
pt.Festa=Já instalou. Eles só querem terminar a dança.
pt.FestaPula=Com pressa? Clique neles.
pt.Resumo=Vão junto:
pt.AbreVRto3D=Instalar o VRto3D agora
pt.AbreVMT=Instalar o VMT agora
pt.AbreSteamVR=Instalar o SteamVR agora
pt.AbreSteam=Baixar a Steam primeiro, o SteamVR mora lá
pt.Depois=O SteamVR vai primeiro. Quando ele terminar, abra o VBT-Motion, que de lá ele puxa o resto.
pt.FimFalha=Um download escapou. No programa tem um botão pra tentar de novo.
pt.ApagaDados=Jogo fora também suas configurações, calibração e sons?%n%nSe acha que volta, guarde.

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
Filename: "{code:PastaBaixados}\VMT-Setup.exe"; Description: "{cm:AbreVMT}"; Flags: postinstall shellexec waituntilterminated skipifsilent; Check: Baixado('VMT-Setup.exe') and TemSteamVR
Filename: "{app}\VBT-Motion.exe"; Description: "{cm:LaunchProgram,VBT-Motion}"; Flags: nowait postinstall skipifsilent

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
  Gato, Par: TBitmapImage;
  Quadros: array of TPngImage;
  Nomes: array of String;
  Musica: TNewButton;
  Atalho: TNewCheckBox;
  Toca, Anima, Falhou, Pula: Boolean;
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
  if Par.Visible then begin
    Gato.PngImage := Imagem(Format('gato%.2d.png', [Quadro mod DANCAGATO]));
    Par.PngImage := Imagem(Format('b%.3d.png', [Quadro mod VOLTA]));
  end;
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

{ Os dois dançando, lado a lado, no pé da página. }
procedure PoeDupla(Onde: TWinControl; Largura, Altura: Integer);
begin
  Gato.Parent := Onde;
  Par.Parent := Onde;
  Gato.Left := Largura div 2 - Gato.Width;
  Gato.Top := Altura - Gato.Height;
  Par.Left := Largura div 2 + ScaleX(10);
  Par.Top := Altura - Par.Height;
  SemPiscar(Onde);
  Gato.Visible := True;
  Par.Visible := True;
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
  Par := TBitmapImage.Create(WizardForm);
  Par.Visible := False;
  Par.Parent := WizardForm.InstallingPage;
  Par.Stretch := True;
  Par.Width := ScaleX(94);
  Par.Height := ScaleY(180);
  Par.OnClick := @AoPular;
  Par.PngImage := Imagem('b000.png');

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
    PoeDupla(Baixa.Surface, Baixa.SurfaceWidth, Baixa.SurfaceHeight);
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
    PoeDupla(WizardForm.InstallingPage, WizardForm.InstallingPage.ClientWidth, WizardForm.InstallingPage.ClientHeight);
    Comeco := GetTickCount;
  end;
  if Pagina = wpFinished then begin
    Par.Visible := False;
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

{ Tudo já está instalado aqui: num PC rápido, a dança só termina antes de seguir. Clicar nela pula. }
procedure CurStepChanged(Etapa: TSetupStep);
var
  M: TMsg;
begin
  if (Etapa <> ssPostInstall) or WizardSilent or not Anima or not Toca then
    exit;
  if GetTickCount - Comeco < FESTA then begin
    WizardForm.StatusLabel.Caption := CustomMessage('Festa');
    WizardForm.FilenameLabel.Caption := CustomMessage('FestaPula');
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
