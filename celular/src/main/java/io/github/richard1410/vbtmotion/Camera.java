package io.github.richard1410.vbtmotion;

import android.annotation.SuppressLint;
import android.content.Context;
import android.graphics.ImageFormat;
import android.hardware.camera2.CameraAccessException;
import android.hardware.camera2.CameraCaptureSession;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraDevice;
import android.hardware.camera2.CameraManager;
import android.hardware.camera2.CaptureRequest;
import android.hardware.camera2.params.StreamConfigurationMap;
import android.media.Image;
import android.media.ImageReader;
import android.media.MediaCodec;
import android.media.MediaCodecInfo;
import android.media.MediaFormat;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.HandlerThread;
import android.util.Range;
import android.util.Size;
import android.util.SizeF;
import android.view.Surface;

import com.google.zxing.BinaryBitmap;
import com.google.zxing.DecodeHintType;
import com.google.zxing.PlanarYUVLuminanceSource;
import com.google.zxing.ReaderException;
import com.google.zxing.common.HybridBinarizer;
import com.google.zxing.qrcode.QRCodeReader;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

import okio.ByteString;

/** A câmera do celular: lê o QR do PC ou vira webcam, em H.264, com o codificador do próprio aparelho. */
class Camera {
    interface Ouve {
        void qr(String txt);
        void filmando(int larg, int alt, int fps, boolean temLuz, boolean temAberta);
        void falhou(String porque);
    }

    private final CameraManager m;
    private final Ouve ouve;
    private final HandlerThread fio = new HandlerThread("camera");
    private final Handler h;
    private CameraDevice cam;
    private CameraCaptureSession sessao;
    private ImageReader leitor;
    private MediaCodec cod;
    private CaptureRequest.Builder pedido;
    private float abre = 1;  // o menor zoom: abaixo de 1, a lente grande-angular
    private boolean temLuz;
    private volatile double foco;  // distância focal em larguras da imagem, sem zoom; 0 se o aparelho não diz
    private volatile boolean aberta;
    private volatile boolean viva = true;

    // imagem -> PC
    private byte[] cabeca = new byte[0];
    private int taxa, maxima, calma;
    private boolean pulando = true;  // começa num quadro inteiro
    private Canal canal;

    Camera(Context c, Ouve ouve) {
        m = c.getSystemService(CameraManager.class);
        this.ouve = ouve;
        fio.start();
        h = new Handler(fio.getLooper());
    }

    /** Quanto girar a imagem para ela ficar em pé. aparelho: 0, 90, 180 ou 270, como o OrientationEventListener conta. */
    int giro(boolean frente, int aparelho) {
        try {
            Integer s = m.getCameraCharacteristics(qual(frente)).get(CameraCharacteristics.SENSOR_ORIENTATION);
            return ((s == null ? 90 : s) + (frente ? -aparelho : aparelho) + 360) % 360;
        } catch (CameraAccessException | IllegalArgumentException e) {
            return 0;
        }
    }

    private String qual(boolean frente) throws CameraAccessException {
        int quer = frente ? CameraCharacteristics.LENS_FACING_FRONT : CameraCharacteristics.LENS_FACING_BACK;
        String[] ids = m.getCameraIdList();
        for (String id : ids) {
            Integer lado = m.getCameraCharacteristics(id).get(CameraCharacteristics.LENS_FACING);
            if (lado != null && lado == quer) return id;
        }
        if (ids.length == 0) throw new IllegalArgumentException("sem câmera");
        return ids[0];
    }

    /** A maior imagem que não passa do pedido, na mesma proporção; se não houver, a maior que cabe. */
    static Size escolhe(Size[] tem, int larg, int alt) {
        Size boa = null;
        for (int volta = 0; volta < 2 && boa == null; volta++)
            for (Size s : tem) {
                if (s.getWidth() > larg || s.getHeight() > alt || volta == 0 && s.getWidth() * alt != s.getHeight() * larg) continue;
                if (boa == null || s.getWidth() * s.getHeight() > boa.getWidth() * boa.getHeight()) boa = s;
            }
        return boa == null ? tem[tem.length - 1] : boa;
    }

    /** A faixa de fps mais rápida que não passa do pedido; entre iguais, a que não deixa cair no escuro. */
    static Range<Integer> ritmo(Range<Integer>[] tem, int fps) {
        Range<Integer> boa = null;
        for (Range<Integer> r : tem)
            if (r.getUpper() <= fps && (boa == null || r.getUpper() > boa.getUpper() || r.getUpper().equals(boa.getUpper()) && r.getLower() > boa.getLower())) boa = r;
        return boa == null ? tem[0] : boa;
    }

    /** Prévia do tamanho certo para a tela, antes de abrir. */
    Size previa(boolean frente, int larg, int alt) {
        try {
            StreamConfigurationMap t = m.getCameraCharacteristics(qual(frente)).get(CameraCharacteristics.SCALER_STREAM_CONFIGURATION_MAP);
            return escolhe(t.getOutputSizes(android.graphics.SurfaceTexture.class), Math.min(larg, 1920), Math.min(alt, 1080));
        } catch (CameraAccessException | IllegalArgumentException e) {
            return new Size(1280, 720);
        }
    }

    void leQr(Surface tela) {
        leitor = ImageReader.newInstance(1280, 720, ImageFormat.YUV_420_888, 2);
        QRCodeReader zx = new QRCodeReader();
        leitor.setOnImageAvailableListener(l -> {
            try (Image i = l.acquireLatestImage()) {
                if (i == null || !viva) return;
                Image.Plane p = i.getPlanes()[0];
                byte[] y = new byte[p.getBuffer().remaining()];
                p.getBuffer().get(y);
                int passo = p.getRowStride();
                if (y.length < passo * i.getHeight()) y = Arrays.copyOf(y, passo * i.getHeight());
                String txt = zx.decode(new BinaryBitmap(new HybridBinarizer(new PlanarYUVLuminanceSource(y, passo, i.getHeight(), 0, 0, i.getWidth(), i.getHeight(), false))),
                        Collections.singletonMap(DecodeHintType.TRY_HARDER, true)).getText();
                if (viva) ouve.qr(txt);
            } catch (ReaderException | IllegalStateException e) {
                zx.reset();  // ainda sem QR neste quadro
            }
        }, h);
        abre(false, Arrays.asList(tela, leitor.getSurface()), null, () -> { });
    }

    void filma(Surface tela, Canal canal, boolean frente, int larg, int alt, int fps) {
        this.canal = canal;
        h.post(() -> {
            if (!viva) return;
            try {
                CameraCharacteristics c = m.getCameraCharacteristics(qual(frente));
                StreamConfigurationMap t = c.get(CameraCharacteristics.SCALER_STREAM_CONFIGURATION_MAP);
                Size s = escolhe(t.getOutputSizes(MediaCodec.class), larg, alt);
                Range<Integer> r = ritmo(c.get(CameraCharacteristics.CONTROL_AE_AVAILABLE_TARGET_FPS_RANGES), fps);
                long quadro = t.getOutputMinFrameDuration(MediaCodec.class, s);
                int f = quadro > 0 ? (int) Math.min(r.getUpper(), Math.round(1e9 / quadro)) : r.getUpper();
                Range<Integer> faixa = f < r.getUpper() ? ritmo(c.get(CameraCharacteristics.CONTROL_AE_AVAILABLE_TARGET_FPS_RANGES), f) : r;
                foco = foco(c, s);
                maxima = taxa = (int) Math.max(4e6, Math.min(50e6, s.getWidth() * (double) s.getHeight() * f * .13));
                Surface entrada = codifica(s, f);
                abre(frente, Arrays.asList(tela, entrada), faixa, () -> ouve.filmando(s.getWidth(), s.getHeight(), f, temLuz, abre < 1));
            } catch (CameraAccessException | IOException | RuntimeException e) {
                falhou(e);
            }
        });
    }

    /** O quanto a lente abre, pelo que o fabricante informou: o PC precisa disto para medir distâncias. */
    private static double foco(CameraCharacteristics c, Size s) {
        SizeF chapa = c.get(CameraCharacteristics.SENSOR_INFO_PHYSICAL_SIZE);
        float[] f = c.get(CameraCharacteristics.LENS_INFO_AVAILABLE_FOCAL_LENGTHS);
        return chapa == null || f == null || f.length == 0 || chapa.getWidth() <= 0 || chapa.getHeight() <= 0 ? 0
                : f[0] / Math.min(chapa.getWidth(), chapa.getHeight() * s.getWidth() / s.getHeight());
    }

    private Surface codifica(Size s, int fps) throws IOException {
        MediaFormat f = MediaFormat.createVideoFormat(MediaFormat.MIMETYPE_VIDEO_AVC, s.getWidth(), s.getHeight());
        f.setInteger(MediaFormat.KEY_COLOR_FORMAT, MediaCodecInfo.CodecCapabilities.COLOR_FormatSurface);
        f.setInteger(MediaFormat.KEY_BIT_RATE, taxa);
        f.setInteger(MediaFormat.KEY_FRAME_RATE, fps);
        f.setInteger(MediaFormat.KEY_I_FRAME_INTERVAL, 2);
        f.setInteger(MediaFormat.KEY_PRIORITY, 0);  // tempo real
        f.setInteger(MediaFormat.KEY_LATENCY, 1);
        cod = MediaCodec.createEncoderByType(MediaFormat.MIMETYPE_VIDEO_AVC);
        cod.setCallback(new MediaCodec.Callback() {
            @Override public void onInputBufferAvailable(MediaCodec c, int i) { }

            @Override public void onOutputBufferAvailable(MediaCodec c, int i, MediaCodec.BufferInfo b) {
                try {
                    ByteBuffer d = c.getOutputBuffer(i);
                    byte[] x = new byte[b.size];
                    d.position(b.offset);
                    d.get(x);
                    c.releaseOutputBuffer(i, false);
                    if ((b.flags & MediaCodec.BUFFER_FLAG_CODEC_CONFIG) != 0) cabeca = x;
                    else if (b.size > 0) manda(x, (b.flags & MediaCodec.BUFFER_FLAG_KEY_FRAME) != 0);
                } catch (IllegalStateException ignored) { }  // fechou no meio
            }

            @Override public void onError(MediaCodec c, MediaCodec.CodecException e) { falhou(e); }

            @Override public void onOutputFormatChanged(MediaCodec c, MediaFormat f) { }
        }, h);
        try {
            cod.configure(f, null, null, MediaCodec.CONFIGURE_FLAG_ENCODE);
        } catch (IllegalStateException | IllegalArgumentException e) {  // codificador antigo não conhece os pedidos de rapidez
            cod.reset();
            f = MediaFormat.createVideoFormat(MediaFormat.MIMETYPE_VIDEO_AVC, s.getWidth(), s.getHeight());
            f.setInteger(MediaFormat.KEY_COLOR_FORMAT, MediaCodecInfo.CodecCapabilities.COLOR_FormatSurface);
            f.setInteger(MediaFormat.KEY_BIT_RATE, taxa);
            f.setInteger(MediaFormat.KEY_FRAME_RATE, fps);
            f.setInteger(MediaFormat.KEY_I_FRAME_INTERVAL, 2);
            cod.configure(f, null, null, MediaCodec.CONFIGURE_FLAG_ENCODE);
        }
        Surface x = cod.createInputSurface();
        cod.start();
        return x;
    }

    /** Um quadro codificado. Rede lenta: joga fora até o próximo quadro inteiro e baixa a qualidade; atraso atrapalha mais que imagem pior. */
    private void manda(byte[] x, boolean inteiro) {
        if (!canal.pronto) {
            pulando = true;
            return;
        }
        if (!pulando && canal.atraso() > (canal.longe ? 700 : 150)) {
            pulando = true;
            ajusta(MediaCodec.PARAMETER_KEY_VIDEO_BITRATE, taxa = Math.max(canal.longe ? 400000 : 1500000, taxa * 7 / 10));
            calma = 0;
        }
        if (pulando) {
            if (!inteiro || canal.atraso() > 0) {
                if (canal.atraso() == 0) ajusta(MediaCodec.PARAMETER_KEY_REQUEST_SYNC_FRAME, 0);
                return;
            }
            pulando = false;
        }
        if (++calma % 180 == 0 && taxa < maxima) ajusta(MediaCodec.PARAMETER_KEY_VIDEO_BITRATE, taxa = Math.min(maxima, taxa * 11 / 10));
        byte[] tudo = new byte[1 + (inteiro ? cabeca.length : 0) + x.length];
        tudo[0] = 2;
        if (inteiro) System.arraycopy(cabeca, 0, tudo, 1, cabeca.length);
        System.arraycopy(x, 0, tudo, tudo.length - x.length, x.length);
        canal.filma(ByteString.of(tudo));
        if (inteiro && foco > 0) canal.manda("{\"foco\":" + foco * (aberta ? abre : 1) + "}");  // de novo a cada 2 s: o PC pode ter sido reaberto
    }

    private void ajusta(String k, int v) {
        Bundle b = new Bundle();
        b.putInt(k, v);
        cod.setParameters(b);
    }

    @SuppressLint("MissingPermission")  // a Tela só chama depois de permitida
    private void abre(boolean frente, List<Surface> saidas, Range<Integer> faixa, Runnable foi) {
        try {
            String id = qual(frente);
            m.openCamera(id, new CameraDevice.StateCallback() {
                @Override public void onOpened(CameraDevice c) {
                    cam = c;
                    if (!viva) {
                        c.close();
                        return;
                    }
                    try {
                        c.createCaptureSession(saidas, new CameraCaptureSession.StateCallback() {
                            @Override public void onConfigured(CameraCaptureSession s) {
                                sessao = s;
                                try {
                                    s.setRepeatingRequest(pedido(c, id, saidas, faixa), null, h);
                                    foi.run();
                                } catch (CameraAccessException | IllegalStateException | IllegalArgumentException e) {
                                    if (viva) falhou(e);
                                }
                            }

                            @Override public void onConfigureFailed(CameraCaptureSession s) { falhou(null); }
                        }, h);
                    } catch (CameraAccessException | IllegalStateException | IllegalArgumentException e) {
                        if (viva) falhou(e);
                    }
                }

                @Override public void onDisconnected(CameraDevice c) {
                    c.close();
                    falhou(null);
                }

                @Override public void onError(CameraDevice c, int e) {
                    c.close();
                    falhou(null);
                }
            }, h);
        } catch (CameraAccessException | IllegalArgumentException | SecurityException e) {
            falhou(e);
        }
    }

    private CaptureRequest pedido(CameraDevice c, String id, List<Surface> saidas, Range<Integer> faixa) throws CameraAccessException {
        CaptureRequest.Builder b = c.createCaptureRequest(faixa == null ? CameraDevice.TEMPLATE_PREVIEW : CameraDevice.TEMPLATE_RECORD);
        for (Surface s : saidas) b.addTarget(s);
        CameraCharacteristics k = m.getCameraCharacteristics(id);
        int[] focos = k.get(CameraCharacteristics.CONTROL_AF_AVAILABLE_MODES);
        for (int f : focos == null ? new int[0] : focos)
            if (f == CaptureRequest.CONTROL_AF_MODE_CONTINUOUS_VIDEO) b.set(CaptureRequest.CONTROL_AF_MODE, f);
        if (faixa != null) {
            b.set(CaptureRequest.CONTROL_AE_TARGET_FPS_RANGE, faixa);
            b.set(CaptureRequest.CONTROL_VIDEO_STABILIZATION_MODE, CaptureRequest.CONTROL_VIDEO_STABILIZATION_MODE_OFF);  // atrasa e corta a imagem; o celular está parado
        }
        temLuz = Boolean.TRUE.equals(k.get(CameraCharacteristics.FLASH_INFO_AVAILABLE));
        Range<Float> zoom = Build.VERSION.SDK_INT >= 30 ? k.get(CameraCharacteristics.CONTROL_ZOOM_RATIO_RANGE) : null;
        if (zoom != null) abre = zoom.getLower();
        pedido = b;
        return b.build();
    }

    /** A lanterna, para quarto escuro, e a lente grande-angular, para quarto pequeno. */
    void ajeita(boolean luz, boolean aberta) {
        h.post(() -> {
            if (!viva || sessao == null || pedido == null) return;
            if (temLuz) pedido.set(CaptureRequest.FLASH_MODE, luz ? CaptureRequest.FLASH_MODE_TORCH : CaptureRequest.FLASH_MODE_OFF);
            this.aberta = aberta && Build.VERSION.SDK_INT >= 30 && abre < 1;
            if (Build.VERSION.SDK_INT >= 30 && abre < 1) pedido.set(CaptureRequest.CONTROL_ZOOM_RATIO, aberta ? abre : 1f);
            try {
                sessao.setRepeatingRequest(pedido.build(), null, h);
            } catch (CameraAccessException | IllegalStateException | IllegalArgumentException ignored) { }  // continua filmando como estava
        });
    }

    private void falhou(Exception e) {
        if (viva) ouve.falhou(e == null ? "" : String.valueOf(e.getMessage()));
    }

    void fecha() {
        viva = false;
        h.post(() -> {
            try {
                if (sessao != null) sessao.close();
                if (cam != null) cam.close();
                if (cod != null) {
                    cod.stop();
                    cod.release();
                }
                if (leitor != null) leitor.close();
            } catch (IllegalStateException ignored) { }
            fio.quitSafely();
        });
        try {
            fio.join(1500);  // outra só pode abrir depois desta soltar o aparelho
        } catch (InterruptedException ignored) { }
    }
}
