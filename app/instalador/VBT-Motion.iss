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
en.WelcomeLabel1=Hi! Let's get VBT-Motion ready
en.WelcomeLabel2=It turns your webcam or phone into body, hand and face tracking for VRChat. It's free, and no picture ever leaves your PC.%n%nYou choose where everything goes. Nothing extra is downloaded unless you tick it.
en.FinishedHeadingLabel=All set!
pt.WelcomeLabel1=Oi! Vamos preparar o VBT-Motion
pt.WelcomeLabel2=Ele transforma sua webcam ou celular em rastreamento de corpo, mãos e rosto para o VRChat. É grátis, e nenhuma imagem sai do seu PC.%n%nVocê escolhe onde tudo fica. Nada extra é baixado sem você marcar.
pt.FinishedHeadingLabel=Tudo pronto!

[CustomMessages]
en.MusicaLiga=Play music
en.MusicaDesliga=Stop music
en.Jeito=How do you want to play?
en.JeitoSub=This only picks what the next screen suggests. You can change it later in the app.
en.Jeito0=Without a headset, on the monitor
en.Jeito1=With my phone in a VR Box
en.Jeito2=With a headset connected to the PC
en.Jeito3=With a Quest on its own
en.Extras=Do you want help with the other programs?
en.ExtrasSub=They are free and made by other people. Untick anything you'd rather install yourself.
en.ExtrasTxt=VBT-Motion talks to VRChat through these:
en.SteamVR=SteamVR. Steam opens and asks where to put it
en.VRto3D=VRto3D, the virtual headset (3 MB download)
en.VMT=VMT, the virtual hands and trackers (5 MB download)
en.JaTem=already installed
en.NaoPrecisa=not needed for the way you play
en.Pasta=Where should the downloads go?
en.PastaSub=The installers for the programs you ticked are saved here. You can delete them later.
en.PastaTxt=Each one also asks where to install itself when it opens.
en.Baixando=Downloading
en.BaixandoSub=Straight from each project's official page.
en.Falhou=I couldn't download %1. VBT-Motion will still be installed, and the list on the right side of the app has a button to get it later.%n%nDetails: %2
en.Festa=All installed. They're just finishing the dance.
en.FestaPula=In a hurry? Click them.
en.Resumo=Extra programs:
en.AbreVRto3D=Install VRto3D now
en.AbreVMT=Install VMT now
en.AbreSteamVR=Install SteamVR now, through Steam
en.AbreSteam=Get Steam first. It's needed for SteamVR
en.Depois=SteamVR has to be there first. When it finishes, open VBT-Motion: the list on the right opens what you downloaded.
en.FimFalha=One download didn't work. The app has a button to try again.
en.ApagaDados=Do you also want to delete your settings, calibration and your own sounds?%n%nIf you plan to install again, keep them.
pt.MusicaLiga=Ligar a música
pt.MusicaDesliga=Desligar a música
pt.Jeito=Como você quer jogar?
pt.JeitoSub=Isto só define o que a próxima tela sugere. Dá para mudar depois, no programa.
pt.Jeito0=Sem headset, pelo monitor
pt.Jeito1=Com o celular num VR Box
pt.Jeito2=Com um headset ligado ao PC
pt.Jeito3=Com um Quest sozinho
pt.Extras=Quer ajuda com os outros programas?
pt.ExtrasSub=São grátis e feitos por outras pessoas. Desmarque o que preferir instalar por conta própria.
pt.ExtrasTxt=O VBT-Motion conversa com o VRChat por meio deles:
pt.SteamVR=SteamVR. A Steam abre e pergunta onde colocar
pt.VRto3D=VRto3D, o headset virtual (baixa 3 MB)
pt.VMT=VMT, as mãos e os trackers virtuais (baixa 5 MB)
pt.JaTem=já instalado
pt.NaoPrecisa=não precisa para o seu jeito de jogar
pt.Pasta=Onde guardar o que for baixado?
pt.PastaSub=Os instaladores dos programas que você marcou ficam aqui. Pode apagar depois.
pt.PastaTxt=Cada um também pergunta onde se instalar quando abrir.
pt.Baixando=Baixando
pt.BaixandoSub=Direto da página oficial de cada projeto.
pt.Falhou=Não consegui baixar o %1. O VBT-Motion vai ser instalado mesmo assim, e a lista à direita do programa tem um botão para pegar depois.%n%nDetalhes: %2
pt.Festa=Tudo instalado. Eles só estão terminando a dança.
pt.FestaPula=Com pressa? Clique neles.
pt.Resumo=Outros programas:
pt.AbreVRto3D=Instalar o VRto3D agora
pt.AbreVMT=Instalar o VMT agora
pt.AbreSteamVR=Instalar o SteamVR agora, pela Steam
pt.AbreSteam=Baixar a Steam primeiro. O SteamVR precisa dela
pt.Depois=O SteamVR precisa vir primeiro. Quando ele terminar, abra o VBT-Motion: a lista à direita abre o que você baixou.
pt.FimFalha=Um dos downloads não deu certo. O programa tem um botão para tentar de novo.
pt.ApagaDados=Quer apagar também suas configurações, calibração e sons próprios?%n%nSe pretende instalar de novo, guarde.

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
  for I := 0 to 3 do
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
  Musica.Width := ScaleX(135);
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
  Result := (Pagina = Pasta.ID) and not Quer(1) and not Quer(2);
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
