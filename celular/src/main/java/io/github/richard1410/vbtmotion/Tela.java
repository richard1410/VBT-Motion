package io.github.richard1410.vbtmotion;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.graphics.SurfaceTexture;
import android.hardware.SensorManager;
import android.net.Uri;
import android.net.http.SslCertificate;
import android.net.http.SslError;
import android.os.Build;
import android.os.Bundle;
import android.util.Size;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.OrientationEventListener;
import android.view.Surface;
import android.view.TextureView;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.SslErrorHandler;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;

import org.json.JSONObject;

import java.io.IOException;
import java.io.InputStream;
import java.net.InetAddress;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.UUID;

/** A única tela. O que aparece é a página do PC (a mesma, guardada aqui, enquanto não há PC); aqui fica o que uma página não consegue fazer. */
public class Tela extends Activity implements TextureView.SurfaceTextureListener, Camera.Ouve {
    private static final String INICIO = "file:///android_asset/celular.html";
    private WebView web;
    private FrameLayout raiz;
    private TextureView previa;  // uma nova a cada vez: só existe enquanto a câmera está aberta
    private SharedPreferences dados;
    private Camera camera;
    private OrientationEventListener deitou;
    private String base = "", papel = "", chave = "", recado = "", aviso = "", cabo;
    private boolean frente, qr, telaPronta, cheia;
    private int larg = 1920, alt = 1080, fps = 60, aparelho;
    private int livreW, livreH;  // o que o painel da página deixa livre para a imagem
    private Size tamPrevia = new Size(16, 9);

    @SuppressLint("SetJavaScriptEnabled")
    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        dados = Canal.dados(this);
        frente = dados.getBoolean("frente", false);
        if (!dados.contains("id")) dados.edit().putString("id", UUID.randomUUID().toString().replace("-", "").substring(0, 16)).apply();
        raiz = new FrameLayout(this) {
            @Override protected void onLayout(boolean mudou, int e, int c, int d, int f) {
                super.onLayout(mudou, e, c, d, f);
                enquadra(d - e, f - c);
            }
        };
        raiz.setBackgroundColor(getColor(R.color.fundo));
        web = new WebView(this);
        web.setBackgroundColor(Color.TRANSPARENT);  // a página some por cima da câmera quando quer
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.getSettings().setAllowContentAccess(false);
        web.addJavascriptInterface(new Ponte(), "VBT");
        web.setWebViewClient(new Paginas());
        raiz.addView(web, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        raiz.setOnApplyWindowInsetsListener((v, i) -> {
            if (cheia) v.setPadding(0, 0, 0, 0);
            else v.setPadding(i.getSystemWindowInsetLeft(), i.getSystemWindowInsetTop(), i.getSystemWindowInsetRight(), i.getSystemWindowInsetBottom());
            return i;
        });
        setContentView(raiz);
        deitou = new OrientationEventListener(this) {
            @Override public void onOrientationChanged(int g) {
                if (g < 0) return;  // deitado na mesa: vale o último
                int perto = (g + 45) / 90 % 4 * 90, longe = Math.abs((g - perto + 540) % 360 - 180);
                if (perto != aparelho && longe < 30) {
                    aparelho = perto;
                    gira();
                }
            }
        };
        aparelho = (360 - getWindowManager().getDefaultDisplay().getRotation() * 90) % 360;
        onNewIntent(getIntent());
        if (web.getUrl() == null) web.loadUrl(INICIO);
    }

    /** O PC abriu o aplicativo pelo cabo. Qualquer programa pode mandar isto, então quem conecta é a pessoa, com um toque. */
    @Override protected void onNewIntent(Intent i) {
        Uri u = i.getData();
        if (u != null && "http".equals(u.getScheme()) && "localhost".equals(u.getHost())) {
            cabo = u.toString();
            larga();
            web.loadUrl(INICIO);
        }
    }

    private void abre(String url) {
        Uri u = Uri.parse(url);
        base = u.getScheme() + "://" + u.getAuthority() + "/";
        web.loadUrl(url);
    }

    /** O QR do PC: https://IP:porta/?o=outros,IPs#chave.digital, na rede de casa, ou https://nome.trycloudflare.com/#chave, pela internet. */
    private boolean doPc(String txt) {
        Uri u = Uri.parse(txt);
        String[] f = String.valueOf(u.getFragment()).split("\\.");
        if ("https".equals(u.getScheme()) && u.getHost() != null && u.getHost().matches("[a-z0-9-]+\\.trycloudflare\\.com") && u.getPort() < 0 && f[0].length() > 15) return true;
        if (!"https".equals(u.getScheme()) || u.getHost() == null || !u.getHost().matches("[0-9.]{7,15}") || f.length != 2 || f[1].length() != 43) return false;
        try {
            InetAddress a = InetAddress.getByName(u.getHost());
            if (!a.isSiteLocalAddress() && !a.isLinkLocalAddress() && !a.isLoopbackAddress() && !u.getHost().startsWith("100.")) return false;
        } catch (IOException e) {
            return false;
        }
        dados.edit().putString("digital", f[1]).putString("pc", "https://" + u.getAuthority() + "/")
                .putString("outros", u.getQueryParameter("o") == null ? "" : u.getQueryParameter("o").replaceAll("[^0-9.,]", "")).apply();
        return true;
    }

    /** Abre o PC pelo primeiro endereço que responder. Ele pode ter vários, e o roteador pode ter trocado o que o QR dizia. */
    private void procura(String chave) {
        Uri pc = Uri.parse(dados.getString("pc", ""));
        js("procurando");
        new Thread(() -> {
            String host = Acha.pc((pc.getHost() + "," + dados.getString("outros", "")).split(","), pc.getPort(), dados.getString("digital", ""));
            runOnUiThread(() -> {
                if (isDestroyed() || cabo != null) return;
                if (host == null) js("sumiu");
                else {
                    dados.edit().putString("pc", "https://" + host + ":" + pc.getPort() + "/").apply();
                    abre("https://" + host + ":" + pc.getPort() + "/#" + chave);
                }
            });
        }).start();
    }

    private void js(String f, Object... args) {
        StringBuilder s = new StringBuilder("window.").append(f).append("&&window.").append(f).append("(");
        for (int i = 0; i < args.length; i++) s.append(i > 0 ? "," : "").append(args[i] instanceof String ? JSONObject.quote((String) args[i]) : args[i]);
        runOnUiThread(() -> web.evaluateJavascript(s.append(")").toString(), null));
    }

    // ---- papéis
    private void liga() {
        solta();
        if (papel.equals("camera")) {
            if (falta(Manifest.permission.CAMERA)) return;
            getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        } else {
            if (Sensor.giroscopio(getSystemService(SensorManager.class)) == null) {
                js("doApp", "{\"erro\":\"giroscopio\"}");
                return;
            }
            if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED)
                requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 2);  // sem ela funciona igual, só não aparece a notificação
        }
        Sensor.canal = new Canal(getApplicationContext(), base, papel, chave, this::chegou);
        if (papel.equals("sensor")) ligaServico();
    }

    private void ligaServico() {
        Intent i = new Intent(this, Sensor.class).putExtra("texto", aviso);
        if (Build.VERSION.SDK_INT >= 26) startForegroundService(i);
        else startService(i);
    }

    private void chegou(JSONObject m) {
        if (m.has("ok") && papel.equals("camera")) {
            int antes = larg * alt * fps;
            if (m.optJSONArray("camera") != null) {
                larg = m.optJSONArray("camera").optInt(0, larg);
                alt = m.optJSONArray("camera").optInt(1, alt);
                fps = m.optJSONArray("camera").optInt(2, fps);
            }
            if (camera == null || larg * alt * fps != antes) mostraPrevia(false);  // o PC pediu outra qualidade
            gira();
        }
        js("doApp", m.toString());
    }

    private void gira() {
        if (papel.equals("camera") && camera != null && Sensor.canal != null)
            Sensor.canal.manda("{\"giro\":" + (camera.giro(frente, aparelho) + dados.getInt("giro" + frente, 0)) % 360 + ",\"espelho\":" + dados.getBoolean("espelho" + frente, false) + "}");
    }

    /** Solta a câmera, o sensor e a conexão. */
    private void larga() {
        papel = "";
        solta();
    }

    private void solta() {
        escondePrevia();
        stopService(new Intent(this, Sensor.class));
        if (Sensor.canal != null) Sensor.canal.fecha();
        Sensor.canal = null;
        getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        brilho(-1);
    }

    private void brilho(float b) {
        WindowManager.LayoutParams p = getWindow().getAttributes();
        p.screenBrightness = b;
        getWindow().setAttributes(p);
    }

    private boolean falta(String permissao) {
        if (checkSelfPermission(permissao) == PackageManager.PERMISSION_GRANTED) return false;
        requestPermissions(new String[]{permissao}, 1);
        return true;
    }

    @Override public void onRequestPermissionsResult(int id, String[] p, int[] r) {
        if (id != 1) return;
        boolean sim = r.length > 0 && r[0] == PackageManager.PERMISSION_GRANTED;
        if (!sim) {
            qr = false;
            js("doApp", "{\"erro\":\"permissao\"}");
        } else if (qr) mostraPrevia(true);
        else if (papel.equals("camera")) liga();
    }

    // ---- câmera
    private void mostraPrevia(boolean praQr) {
        escondePrevia();
        qr = praQr;
        camera = new Camera(this, this);
        tamPrevia = camera.previa(!qr && frente, qr ? 1280 : larg, qr ? 720 : alt);
        previa = new TextureView(this);
        previa.setSurfaceTextureListener(this);
        raiz.addView(previa, 0, new FrameLayout.LayoutParams(1, 1));
    }

    private void escondePrevia() {
        if (camera != null) camera.fecha();
        camera = null;
        qr = telaPronta = false;
        if (previa != null) raiz.removeView(previa);
        previa = null;
    }

    /** A imagem do jeito que o PC recebe, inteira no espaço livre. Para ler o QR, enche a tela. */
    private void enquadra(int w, int h) {
        if (previa == null || camera == null) return;
        boolean daFrente = !qr && frente, espelho = !qr && dados.getBoolean("espelho" + frente, false);
        int giro = (360 - getWindowManager().getDefaultDisplay().getRotation() * 90 + (qr ? 0 : dados.getInt("giro" + frente, 0))) % 360;  // o Android entrega em pé para o aparelho em pé
        boolean troca = camera.giro(daFrente, 0) % 180 != 0;
        float cw = troca ? tamPrevia.getHeight() : tamPrevia.getWidth(), ch = troca ? tamPrevia.getWidth() : tamPrevia.getHeight();
        boolean cabe = !qr && livreW > 0;
        float a = (cabe ? livreW : w) / (giro % 180 == 0 ? cw : ch), b = (cabe ? livreH : h) / (giro % 180 == 0 ? ch : cw), k = cabe ? Math.min(a, b) : Math.max(a, b);
        int pw = Math.round(cw * k), ph = Math.round(ch * k), x = (cabe ? web.getLeft() * 2 + livreW : w) / 2 - pw / 2, y = (cabe ? web.getTop() * 2 + livreH : h) / 2 - ph / 2;
        previa.setScaleX(espelho != daFrente ? -1 : 1);  // o Android já espelha a câmera da frente, e o PC recebe sem espelhar
        previa.setRotation(espelho ? -giro : giro);
        if (previa.getLeft() != x || previa.getTop() != y || previa.getWidth() != pw || previa.getHeight() != ph) {
            previa.measure(View.MeasureSpec.makeMeasureSpec(pw, View.MeasureSpec.EXACTLY), View.MeasureSpec.makeMeasureSpec(ph, View.MeasureSpec.EXACTLY));
            previa.layout(x, y, x + pw, y + ph);
        }
    }

    @Override public void onSurfaceTextureAvailable(SurfaceTexture t, int w, int h) {
        if (telaPronta || camera == null) return;
        telaPronta = true;
        t.setDefaultBufferSize(tamPrevia.getWidth(), tamPrevia.getHeight());
        if (qr) camera.leQr(new Surface(t));
        else if (Sensor.canal != null) {
            camera.filma(new Surface(t), Sensor.canal, frente, larg, alt, fps);
            gira();
        }
    }

    @Override public void onSurfaceTextureSizeChanged(SurfaceTexture t, int w, int h) { t.setDefaultBufferSize(tamPrevia.getWidth(), tamPrevia.getHeight()); }

    @Override public boolean onSurfaceTextureDestroyed(SurfaceTexture t) { return true; }

    @Override public void onSurfaceTextureUpdated(SurfaceTexture t) { }

    @Override public void qr(String txt) {
        runOnUiThread(() -> {
            if (!qr) return;
            if (doPc(txt)) {
                escondePrevia();
                if (txt.contains(".trycloudflare.com/")) abre(txt);
                else procura(Uri.parse(txt).getFragment());
            } else js("outroQr");
        });
    }

    @Override public void filmando(int w, int h, int f, boolean temLuz, boolean temAberta) {
        js("doApp", "{\"filmando\":[" + w + "," + h + "," + f + "],\"luz\":" + temLuz + ",\"aberta\":" + temAberta + "}");
    }

    @Override public void falhou(String porque) {
        runOnUiThread(() -> {
            boolean lia = qr;
            escondePrevia();
            if (!lia) larga();
            js("doApp", "{\"erro\":\"camera\"}");
        });
    }

    @Override protected void onStart() {
        super.onStart();
        if (deitou.canDetectOrientation()) deitou.enable();
        if (papel.equals("camera") && camera == null && Sensor.canal != null && Sensor.canal.pronto) mostraPrevia(false);
    }

    @Override protected void onStop() {
        super.onStop();
        deitou.disable();
        boolean lia = qr;
        if (camera != null) escondePrevia();  // o Android não deixa filmar com o aplicativo escondido
        if (lia) js("paraQr");
    }

    @Override protected void onDestroy() {
        larga();
        web.destroy();
        super.onDestroy();
    }

    // ---- botões do aparelho e joystick
    @Override public void onBackPressed() {
        if (INICIO.equals(web.getUrl()) && !qr) finish();
        else js("volta");
    }

    @Override public boolean dispatchKeyEvent(KeyEvent e) {
        int k = e.getKeyCode();
        boolean jogo = KeyEvent.isGamepadButton(k) || e.isFromSource(InputDevice.SOURCE_GAMEPAD) && k != KeyEvent.KEYCODE_BACK;
        if (!jogo) return super.dispatchKeyEvent(e);
        if (e.getRepeatCount() == 0) js("tecla", "k" + k, e.getAction() == KeyEvent.ACTION_DOWN);
        return true;
    }

    @Override public boolean dispatchGenericMotionEvent(MotionEvent e) {
        if (!e.isFromSource(InputDevice.SOURCE_JOYSTICK)) return super.dispatchGenericMotionEvent(e);
        float x = e.getAxisValue(MotionEvent.AXIS_X), y = e.getAxisValue(MotionEvent.AXIS_Y);
        if (Math.hypot(x, y) < .1) {  // alguns joysticks pequenos só têm a cruz
            x = e.getAxisValue(MotionEvent.AXIS_HAT_X);
            y = e.getAxisValue(MotionEvent.AXIS_HAT_Y);
        }
        js("alavanca", x, -y);
        return true;
    }

    @Override public void onWindowFocusChanged(boolean tem) {
        super.onWindowFocusChanged(tem);
        if (tem && cheia) telaCheia(true);  // o Android devolve as barras quando algo passa na frente
    }

    @SuppressLint("SourceLockedOrientationActivity")
    private void telaCheia(boolean sim) {
        cheia = sim;
        getWindow().getDecorView().setSystemUiVisibility(sim ? View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                | View.SYSTEM_UI_FLAG_LAYOUT_STABLE | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION : 0);
        if (Build.VERSION.SDK_INT >= 28) {
            WindowManager.LayoutParams p = getWindow().getAttributes();
            p.layoutInDisplayCutoutMode = sim ? WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES : WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_DEFAULT;
            getWindow().setAttributes(p);
        }
        setRequestedOrientation(sim ? ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE : ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED);
        if (sim) getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        else if (!papel.equals("camera")) getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        getWindow().getDecorView().requestApplyInsets();
    }

    /** O que a página pode pedir. Só chegam aqui a página guardada e o PC que a pessoa leu. */
    private class Ponte {
        /** As traduções da língua do celular, ou as do inglês. */
        @JavascriptInterface public String textos() {
            for (String l : new String[]{Locale.getDefault().getLanguage(), "en"})
                try (InputStream i = getAssets().open(l + ".json")) {
                    byte[] b = new byte[i.available()];
                    int k = 0;
                    while (k < b.length) k += Math.max(1, i.read(b, k, b.length - k));
                    return new String(b, StandardCharsets.UTF_8);
                } catch (IOException ignored) { }
            return "{}";
        }

        @JavascriptInterface public String versao() {
            try {
                return getPackageManager().getPackageInfo(getPackageName(), 0).versionName;
            } catch (PackageManager.NameNotFoundException e) {
                return "0";
            }
        }

        @JavascriptInterface public String id() { return dados.getString("id", ""); }
        @JavascriptInterface public String par() { return dados.getString("par", ""); }
        @JavascriptInterface public void guarda(String par) { dados.edit().putString("par", par).apply(); }
        @JavascriptInterface public boolean conhece() { return dados.contains("pc") && dados.contains("par"); }
        @JavascriptInterface public boolean noCabo() { return cabo != null; }
        @JavascriptInterface public String recado() {
            String r = recado;
            recado = "";
            return r;
        }

        @JavascriptInterface public void leQr() {
            runOnUiThread(() -> {
                qr = true;
                if (!falta(Manifest.permission.CAMERA)) mostraPrevia(true);
            });
        }

        @JavascriptInterface public void paraQr() { runOnUiThread(Tela.this::escondePrevia); }
        @JavascriptInterface public void deNovo() { runOnUiThread(() -> procura("")); }
        @JavascriptInterface public void peloCabo() {
            runOnUiThread(() -> {
                String u = cabo;
                cabo = null;
                abre(u);
            });
        }

        /** Volta para o começo, com um recado se algo deu errado. */
        @JavascriptInterface public void inicio(String txt) {
            runOnUiThread(() -> {
                larga();
                recado = txt;
                web.loadUrl(INICIO);
            });
        }

        @JavascriptInterface public void liga(String p, String c, String nota) {
            runOnUiThread(() -> {
                papel = p.equals("camera") ? p : "sensor";
                chave = c;
                aviso = nota;
                Tela.this.liga();
            });
        }

        @JavascriptInterface public void envia(String txt) {
            Canal c = Sensor.canal;
            if (c != null) c.manda(txt);
        }

        @JavascriptInterface public void ajeita(boolean luz, boolean aberta) {
            runOnUiThread(() -> {
                if (camera != null) camera.ajeita(luz, aberta);
            });
        }

        /** A tela do Android onde se libera a câmera depois de negada. */
        @JavascriptInterface public void ajustes() {
            startActivity(new Intent(android.provider.Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + getPackageName())));
        }

        @JavascriptInterface public void para() { runOnUiThread(Tela.this::larga); }

        @JavascriptInterface public void troca() {
            runOnUiThread(() -> {
                frente = !frente;
                dados.edit().putBoolean("frente", frente).apply();
                if (camera != null) mostraPrevia(false);
            });
        }

        /** Gira um quarto, espelha ou põe de cabeça para baixo o que a pessoa está vendo. Fica guardado para cada câmera. */
        @JavascriptInterface public void arruma(String faz) {
            runOnUiThread(() -> {
                boolean espelho = dados.getBoolean("espelho" + frente, false);
                int mais = faz.equals("baixo") ? 180 : faz.equals("girar") ? espelho ? 270 : 90 : 0;
                dados.edit().putInt("giro" + frente, (dados.getInt("giro" + frente, 0) + mais) % 360).putBoolean("espelho" + frente, espelho != faz.equals("espelhar")).apply();
                raiz.requestLayout();
                gira();
            });
        }

        @JavascriptInterface public void espaco(double w, double h) {
            runOnUiThread(() -> {
                livreW = (int) w;
                livreH = (int) h;
                raiz.requestLayout();
            });
        }

        @JavascriptInterface public void escurece(boolean sim) { runOnUiThread(() -> brilho(sim ? 0f : -1f)); }
        @JavascriptInterface public void cheia(boolean sim) { runOnUiThread(() -> telaCheia(sim)); }
    }

    private class Paginas extends WebViewClient {
        @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
            String u = r.getUrl().toString();
            if (u.startsWith(INICIO) || u.startsWith(base) && !base.isEmpty()) return false;
            try {
                startActivity(new Intent(Intent.ACTION_VIEW, r.getUrl()));
            } catch (android.content.ActivityNotFoundException ignored) { }
            return true;
        }

        @SuppressLint("WebViewClientOnReceivedSslError")  // o certificado é nosso: só passa o que tem a digital do QR
        @Override public void onReceivedSslError(WebView v, SslErrorHandler h, SslError e) {
            byte[] c = SslCertificate.saveState(e.getCertificate()).getByteArray("x509-certificate");
            if (c != null && Canal.digital(c).equals(dados.getString("digital", "")) && e.getUrl().startsWith(base.replaceFirst("^https", ""), e.getUrl().indexOf(':'))) h.proceed();
            else {
                h.cancel();
                sumiu();
            }
        }

        @Override public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
            if (r.isForMainFrame() && !r.getUrl().toString().startsWith("file:")) sumiu();
        }

        /** O Android encerrou o processo que desenha a página, em geral por falta de memória. Sem isto o aplicativo fecharia sozinho. */
        @Override public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail d) {
            larga();
            recreate();
            return true;
        }

        private void sumiu() {
            larga();
            recado = "sumiu";
            web.loadUrl(INICIO);
        }
    }
}
