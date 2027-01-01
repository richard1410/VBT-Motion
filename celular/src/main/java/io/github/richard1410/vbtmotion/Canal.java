package io.github.richard1410.vbtmotion;

import android.content.Context;
import android.content.SharedPreferences;
import android.net.wifi.WifiManager;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.util.Base64;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.IOException;
import java.net.InetAddress;
import java.net.Socket;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.cert.CertificateException;
import java.security.cert.X509Certificate;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.TimeUnit;

import javax.net.SocketFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManager;
import javax.net.ssl.X509TrustManager;

import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.WebSocket;
import okhttp3.WebSocketListener;
import okio.ByteString;

/** A conversa com o PC. Entra sozinha, reconecta sozinha e só aceita o PC do QR. */
class Canal extends WebSocketListener {
    interface Ouve { void chegou(JSONObject m); }

    private final SharedPreferences dados;
    private final String base, papel, chave;
    private final Ouve ouve;
    private final OkHttpClient cliente;
    private final Handler h = new Handler(Looper.getMainLooper());
    private final WifiManager.WifiLock wifi;  // sem ela o Wi-Fi cochila entre os quadros, e cada cochilo é atraso
    private volatile WebSocket ws;
    private volatile boolean viva = true;
    volatile boolean pronto;
    final boolean longe;  // pela internet
    private final ConcurrentLinkedQueue<Long> voando = new ConcurrentLinkedQueue<>();  // hora de saída dos quadros que o PC ainda não confirmou

    Canal(Context c, String base, String papel, String chave, Ouve ouve) {
        this.dados = dados(c);
        this.base = base;
        longe = base.endsWith(".trycloudflare.com/");
        this.papel = papel;
        this.chave = chave;
        this.ouve = ouve;
        OkHttpClient.Builder b = new OkHttpClient.Builder().socketFactory(new Curta())
                .connectTimeout(longe ? 10 : 5, TimeUnit.SECONDS).readTimeout(0, TimeUnit.SECONDS).pingInterval(longe ? 10 : 4, TimeUnit.SECONDS);
        if (base.startsWith("https") && !longe) {  // na internet o certificado é de verdade: vale a conferência comum
            try {
                X509TrustManager so = new SoEste(dados.getString("digital", ""));
                SSLContext s = SSLContext.getInstance("TLS");
                s.init(null, new TrustManager[]{so}, null);
                b.sslSocketFactory(s.getSocketFactory(), so).hostnameVerifier((nome, sessao) -> true);  // a digital já diz que é o PC certo
            } catch (GeneralSecurityException e) {
                throw new IllegalStateException(e);
            }
        }
        cliente = b.build();
        wifi = ((WifiManager) c.getSystemService(Context.WIFI_SERVICE)).createWifiLock(
                Build.VERSION.SDK_INT >= 29 ? WifiManager.WIFI_MODE_FULL_LOW_LATENCY : WifiManager.WIFI_MODE_FULL_HIGH_PERF, "vbt:canal");
        wifi.acquire();
        liga();
    }

    static SharedPreferences dados(Context c) {
        return c.getSharedPreferences("pc", Context.MODE_PRIVATE);
    }

    static String digital(byte[] certificado) {
        try {
            return Base64.encodeToString(MessageDigest.getInstance("SHA-256").digest(certificado), Base64.URL_SAFE | Base64.NO_PADDING | Base64.NO_WRAP);
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException(e);
        }
    }

    private void liga() {
        if (viva) ws = cliente.newWebSocket(new Request.Builder().url(base + "ws").header("Origin", base.substring(0, base.length() - 1)).build(), this);
    }

    /** Bytes ainda no aplicativo. */
    long fila() { return ws.queueSize(); }

    boolean manda(String txt) { return pronto && ws.send(txt); }

    boolean manda(ByteString b) { return pronto && ws.send(b); }

    void filma(ByteString b) {
        if (!pronto) return;
        voando.add(SystemClock.uptimeMillis());
        ws.send(b);
    }

    /** Há quantos ms espera o quadro mais velho que o PC ainda não confirmou. Conta a fila daqui, a do Android, a da rede e a do PC. */
    long atraso() {
        Long t = voando.peek();
        return t == null ? 0 : SystemClock.uptimeMillis() - t;
    }

    /** A pessoa parou pela notificação: a tela precisa saber. */
    void para() {
        fecha();
        h.post(() -> {
            try {
                ouve.chegou(new JSONObject().put("erro", "parou"));
            } catch (JSONException ignored) { }
        });
    }

    void fecha() {
        viva = pronto = false;
        if (wifi.isHeld()) wifi.release();
        h.removeCallbacksAndMessages(null);
        if (ws != null) ws.close(1000, null);
        cliente.dispatcher().executorService().shutdown();
    }

    @Override public void onOpen(WebSocket w, Response r) {
        voando.clear();
        try {
            w.send(new JSONObject().put("chave", chave).put("par", dados.getString("par", "")).put("id", dados.getString("id", "")).put("papel", papel).put("app", 1).toString());
        } catch (JSONException ignored) { }
    }

    @Override public void onMessage(WebSocket w, String txt) {
        if (txt.equals("{\"v\": 1}")) {
            voando.poll();
            return;
        }
        try {
            JSONObject m = new JSONObject(txt);
            if (m.has("par")) dados.edit().putString("par", m.getString("par")).apply();
            if (m.has("erro")) viva = false;
            if (m.has("ok")) pronto = true;
            m.remove("par");
            h.post(() -> ouve.chegou(m));
        } catch (JSONException ignored) { }
    }

    @Override public void onClosing(WebSocket w, int codigo, String porque) {
        w.close(1000, null);
        caiu();
    }

    @Override public void onFailure(WebSocket w, Throwable t, Response r) { caiu(); }

    private void caiu() {
        pronto = false;
        if (!viva) return;
        h.removeCallbacksAndMessages(this);
        h.post(() -> {
            try {
                ouve.chegou(new JSONObject().put("caiu", 1));
            } catch (JSONException ignored) { }
        });
        h.postAtTime(this::liga, this, SystemClock.uptimeMillis() + 1000);
    }

    /** Fila curta no sistema: imagem velha guardada vira atraso. */
    private static class Curta extends SocketFactory {
        @Override public Socket createSocket() throws IOException {
            Socket s = new Socket();
            s.setTcpNoDelay(true);
            s.setSendBufferSize(192 * 1024);
            return s;
        }

        @Override public Socket createSocket(String a, int p) { throw new UnsupportedOperationException(); }
        @Override public Socket createSocket(String a, int p, InetAddress b, int q) { throw new UnsupportedOperationException(); }
        @Override public Socket createSocket(InetAddress a, int p) { throw new UnsupportedOperationException(); }
        @Override public Socket createSocket(InetAddress a, int p, InetAddress b, int q) { throw new UnsupportedOperationException(); }
    }

    /** O certificado é feito em casa, então nenhuma autoridade o conhece. Vale o que o QR disse: é este e mais nenhum. */
    @android.annotation.SuppressLint("CustomX509TrustManager")
    private static class SoEste implements X509TrustManager {
        private final String digital;

        SoEste(String digital) { this.digital = digital; }

        @Override public void checkClientTrusted(X509Certificate[] c, String t) throws CertificateException { throw new CertificateException(); }

        @Override public void checkServerTrusted(X509Certificate[] c, String t) throws CertificateException {
            if (c.length == 0 || !MessageDigest.isEqual(digital(c[0].getEncoded()).getBytes(), digital.getBytes())) throw new CertificateException("não é o PC do QR");
        }

        @Override public X509Certificate[] getAcceptedIssuers() { return new X509Certificate[0]; }
    }
}
