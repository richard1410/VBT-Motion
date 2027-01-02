package io.github.richard1410.vbtmotion;

import java.io.IOException;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.InterfaceAddress;
import java.net.NetworkInterface;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;

/** Em que endereço o PC atende. Quem garante que é o PC certo é a digital do certificado, conferida depois. */
class Acha {
    private static final int ESPERA = 4000;

    /** O primeiro que atender entre os endereços conhecidos e o que responder ao chamado na rede, ou null. */
    static String pc(String[] hosts, int porta, String digital) {
        BlockingQueue<String> achou = new LinkedBlockingQueue<>();
        chama(porta, digital, achou, true, 900);  // com os dois ligados, o cabo ganha do Wi-Fi
        if (!achou.isEmpty()) return achou.poll();
        for (String h : hosts) if (!h.isEmpty()) new Thread(() -> bate(h, porta, achou)).start();
        new Thread(() -> chama(porta, digital, achou, false, ESPERA)).start();
        try {
            return achou.poll(ESPERA + 500, TimeUnit.MILLISECONDS);
        } catch (InterruptedException e) {
            return null;
        }
    }

    private static void bate(String host, int porta, BlockingQueue<String> achou) {
        try (Socket s = new Socket()) {
            s.connect(new InetSocketAddress(host, porta), ESPERA);
            achou.add(host);
        } catch (IOException | IllegalArgumentException ignored) { }
    }

    private static void chama(int porta, String digital, BlockingQueue<String> achou, boolean soCabo, int espera) {
        try (DatagramSocket s = new DatagramSocket()) {
            s.setBroadcast(true);
            s.setSoTimeout(Math.min(700, espera / 3));
            byte[] m = ("VBT " + digital).getBytes(StandardCharsets.US_ASCII);
            List<InetAddress> todos = new ArrayList<>();
            if (!soCabo) todos.add(InetAddress.getByName("255.255.255.255"));
            for (NetworkInterface i : Collections.list(NetworkInterface.getNetworkInterfaces()))
                if (!soCabo || i.getName().matches("(rndis|usb|ncm).*"))
                    for (InterfaceAddress a : i.getInterfaceAddresses()) if (a.getBroadcast() != null) todos.add(a.getBroadcast());
            if (todos.isEmpty()) return;
            for (long fim = System.currentTimeMillis() + espera; System.currentTimeMillis() < fim; ) {
                for (InetAddress a : todos)
                    try {
                        s.send(new DatagramPacket(m, m.length, a, porta));
                    } catch (IOException ignored) { }  // rede que não deixa chamar todo mundo
                DatagramPacket r = new DatagramPacket(new byte[32], 32);
                try {
                    s.receive(r);
                } catch (IOException e) {
                    continue;
                }
                if (new String(r.getData(), 0, r.getLength(), StandardCharsets.US_ASCII).equals("VBT " + porta)) {
                    achou.add(r.getAddress().getHostAddress());
                    return;
                }
            }
        } catch (IOException ignored) { }
    }
}
