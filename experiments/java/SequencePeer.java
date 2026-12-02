import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

/** Peer for the isolated guest-to-guest validation. Both guests use the same run ID. */
public final class SequencePeer {
    public static void main(String[] args) throws Exception {
        String role = args[0], run = args[3];
        int count = Integer.parseInt(args[4]);
        if (count < 3 || count > 40 || !run.matches("[a-zA-Z0-9-]+")) {
            throw new IllegalArgumentException("invalid run or count");
        }
        NetworkInterface nic = NetworkInterface.getByInetAddress(InetAddress.getByName(args[1]));
        InetAddress addr = InetAddress.getByName(args[2]);
        InetSocketAddress group = new InetSocketAddress(addr, 6789);
        try (MulticastSocket s = new MulticastSocket(6789)) {
            s.setNetworkInterface(nic);
            s.setTimeToLive(1);
            List<Integer> seqs = new ArrayList<>();
            if ("send".equals(role)) {
                seqs.addAll(Arrays.asList(1,0,1));
                for (int i = 2; i < count; i++) seqs.add(i);
                for (int seq : seqs) {
                    byte[] b = (run + ":" + seq).getBytes(StandardCharsets.US_ASCII);
                    s.send(new DatagramPacket(b,b.length,group));
                }
            } else if ("receive".equals(role)) {
                s.joinGroup(group,nic);
                try {
                    System.out.println("JOINED " + args[1] + " " + args[2]);
                    long stop = System.nanoTime() + 6_000_000_000L;
                    while (seqs.size() < count+1 && System.nanoTime() < stop) {
                        s.setSoTimeout((int)Math.max(1,(stop-System.nanoTime())/1_000_000));
                        byte[] b = new byte[256];
                        DatagramPacket p = new DatagramPacket(b,b.length);
                        try { s.receive(p); } catch (SocketTimeoutException timeout) { break; }
                        String v = new String(b,0,p.getLength(),StandardCharsets.US_ASCII);
                        if (v.startsWith(run + ":")) seqs.add(Integer.parseInt(v.substring(run.length()+1)));
                    }
                } finally { s.leaveGroup(group,nic); }
            } else throw new IllegalArgumentException("send or receive required");
            System.out.printf("{\"role\":\"%s\",\"run\":\"%s\",\"sequences\":%s}%n",role,run,seqs);
        }
    }
}
