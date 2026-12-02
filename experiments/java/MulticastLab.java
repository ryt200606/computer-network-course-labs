import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

/** Group delivery and deliberate application-level duplicates/order changes on a local interface. */
public final class MulticastLab {
    static List<Integer> receive(MulticastSocket socket, String run, int bound) throws Exception {
        List<Integer> seen = new ArrayList<>();
        long deadline = System.nanoTime() + 1_000_000_000L;
        byte[] buffer = new byte[256];
        while (seen.size() < bound) {
            long left = deadline - System.nanoTime();
            if (left <= 0) break;
            socket.setSoTimeout((int)Math.max(1, left / 1_000_000));
            DatagramPacket packet = new DatagramPacket(buffer, buffer.length);
            try { socket.receive(packet); } catch (SocketTimeoutException exhausted) { break; }
            String data = new String(buffer, 0, packet.getLength(), StandardCharsets.UTF_8);
            if (data.startsWith(run + ":")) seen.add(Integer.parseInt(data.substring(run.length() + 1)));
        }
        return seen;
    }

    public static void main(String[] args) throws Exception {
        int n = Integer.parseInt(args[0]);
        if (n < 3 || n > 40) throw new IllegalArgumentException("count must be 3..40");
        NetworkInterface nic = null;
        for (NetworkInterface item : Collections.list(NetworkInterface.getNetworkInterfaces())) {
            if (!item.isUp() || !item.supportsMulticast() || item.isLoopback()) continue;
            if (Collections.list(item.getInetAddresses()).stream().anyMatch(a -> a instanceof Inet4Address)) {
                nic = item;
                break;
            }
        }
        if (nic == null) throw new SocketException("No local IPv4 multicast interface");
        // TTL 0 confines this validation to host-local delivery, even on a physical interface.
        InetAddress group = InetAddress.getByName("239.255.79.8");
        InetAddress other = InetAddress.getByName("239.255.79.9");
        String run = UUID.randomUUID().toString();
        try (MulticastSocket rx = new MulticastSocket(0); MulticastSocket tx = new MulticastSocket()) {
            int port = rx.getLocalPort();
            tx.setNetworkInterface(nic);
            tx.setTimeToLive(0);
            tx.setOption(StandardSocketOptions.IP_MULTICAST_LOOP, true);
            InetSocketAddress membership = new InetSocketAddress(group, port);
            rx.joinGroup(membership, nic);
            try {
                List<Integer> order = new ArrayList<>(Arrays.asList(1, 0, 1));
                for (int i = 2; i < n; i++) order.add(i);
                for (int seq : order) {
                    byte[] bytes = (run + ":" + seq).getBytes(StandardCharsets.UTF_8);
                    tx.send(new DatagramPacket(bytes, bytes.length, group, port));
                }
                List<Integer> seen = receive(rx, run, order.size());
                rx.leaveGroup(membership, nic);
                membership = new InetSocketAddress(other, port);
                rx.joinGroup(membership, nic);
                byte[] wrong = (run + ":99").getBytes(StandardCharsets.UTF_8);
                tx.send(new DatagramPacket(wrong, wrong.length, group, port));
                List<Integer> negative = receive(rx, run, 1);
                System.out.println("{\"run\":\"" + run + "\",\"interface_index\":" + nic.getIndex()
                    + ",\"ttl\":0,\"sent\":" + order + ",\"received\":" + seen + ",\"other\":" + negative + "}");
            } finally {
                rx.leaveGroup(membership, nic);
            }
        }
    }
}
