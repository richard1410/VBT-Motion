package io.github.richard1410.vbtmotion;

import android.annotation.SuppressLint;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.hardware.SensorEvent;
import android.hardware.SensorEventListener;
import android.hardware.SensorManager;
import android.os.Build;
import android.os.IBinder;
import android.os.PowerManager;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;

import okio.ByteString;

/** O celular preso no corpo: manda a rotação dele mesmo com a tela apagada. */
public class Sensor extends Service implements SensorEventListener {
    static Canal canal;  // aberto pela Tela, usado aqui
    private static final String PARA = "para";
    private PowerManager.WakeLock acordado;

    @SuppressLint("WakelockTimeout")  // dura o quanto a pessoa jogar; ela para na tela ou na notificação
    @Override public int onStartCommand(Intent i, int f, int id) {
        if (i != null && PARA.equals(i.getAction()) && canal != null) {
            canal.para();
            canal = null;
        }
        if (canal == null) {
            stopSelf();
            return START_NOT_STICKY;
        }
        Notification.Builder n = new Notification.Builder(this);
        if (Build.VERSION.SDK_INT >= 26) {
            getSystemService(NotificationManager.class).createNotificationChannel(new NotificationChannel("sensor", "VBT-Motion", NotificationManager.IMPORTANCE_LOW));
            n = new Notification.Builder(this, "sensor");
        }
        Notification aviso = n.setSmallIcon(R.drawable.aviso).setContentTitle("VBT-Motion").setOngoing(true)
                .setContentText(i == null ? "" : i.getStringExtra("texto"))
                .setContentIntent(PendingIntent.getActivity(this, 0, new Intent(this, Tela.class), PendingIntent.FLAG_IMMUTABLE))
                .addAction(new Notification.Action.Builder(null, getString(R.string.parar), PendingIntent.getService(this, 1, new Intent(this, Sensor.class).setAction(PARA), PendingIntent.FLAG_IMMUTABLE)).build()).build();
        if (Build.VERSION.SDK_INT >= 29) startForeground(1, aviso, ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE);
        else startForeground(1, aviso);
        if (acordado == null) {
            acordado = getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "vbt:sensor");
            acordado.acquire();
            SensorManager s = getSystemService(SensorManager.class);
            s.registerListener(this, giroscopio(s), 16000);
        }
        return START_NOT_STICKY;
    }

    static android.hardware.Sensor giroscopio(SensorManager s) {
        return s.getDefaultSensor(android.hardware.Sensor.TYPE_GAME_ROTATION_VECTOR);
    }

    @Override public void onSensorChanged(SensorEvent e) {
        float[] v = e.values;
        float w = v.length > 3 ? v[3] : (float) Math.sqrt(Math.max(0, 1 - v[0] * v[0] - v[1] * v[1] - v[2] * v[2]));
        ByteBuffer b = ByteBuffer.allocate(17).order(ByteOrder.LITTLE_ENDIAN).put((byte) 1).putFloat(v[0]).putFloat(v[1]).putFloat(v[2]).putFloat(w);
        Canal c = canal;
        if (c != null && c.fila() < 2000) c.manda(ByteString.of(b.array()));  // rede parada: rotação velha não serve
    }

    @Override public void onAccuracyChanged(android.hardware.Sensor s, int a) { }

    @Override public void onDestroy() {
        if (acordado != null) {
            getSystemService(SensorManager.class).unregisterListener(this);
            acordado.release();
        }
        super.onDestroy();
    }

    @Override public IBinder onBind(Intent i) { return null; }
}
