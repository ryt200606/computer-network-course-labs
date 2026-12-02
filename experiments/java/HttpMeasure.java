import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URI;
import java.util.Locale;
import java.util.HexFormat;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

/** One complete JSON record per request. All byte counts are application entity bytes. */
public final class HttpMeasure {
    private static boolean measure(URI uri, int attempt, int timeout) {
        long start = System.nanoTime();
        long bytes = 0, expected = -1;
        double headers = -1, firstBody = -1;
        int status = -1;
        String error = null;
        HttpURLConnection connection = null;
        MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
        try {
            connection = (HttpURLConnection) uri.toURL().openConnection();
            connection.setInstanceFollowRedirects(false);
            connection.setConnectTimeout(timeout);
            connection.setReadTimeout(timeout);
            connection.setUseCaches(false);
            connection.setRequestProperty("Connection", "close");
            connection.setRequestProperty("Accept-Encoding", "identity");
            status = connection.getResponseCode();
            headers = (System.nanoTime() - start) / 1e6;
            expected = connection.getContentLengthLong();
            try (InputStream body = status >= 400 ? connection.getErrorStream() : connection.getInputStream()) {
                byte[] buffer = new byte[8192];
                if (body != null) {
                    int first = body.read();
                    if (first >= 0) {
                        firstBody = (System.nanoTime() - start) / 1e6;
                        digest.update((byte)first);
                        bytes = 1;
                        int n;
                        while ((n = body.read(buffer)) != -1) {
                            bytes += n;
                            digest.update(buffer, 0, n);
                        }
                    }
                }
            }
            if (status != 204 && status != 304 && expected >= 0 && expected != bytes) {
                error = "body_length_mismatch";
            } else if (status >= 400) {
                error = "http_status";
            }
        } catch (IOException e) {
            error = e.getClass().getSimpleName();
        } finally {
            if (connection != null) connection.disconnect();
        }
        double ms = (System.nanoTime() - start) / 1e6;
        String goodput = error == null ? String.format(Locale.ROOT, "%.9f", bytes * 0.008 / ms) : "null";
        System.out.printf(Locale.ROOT,
            "{\"attempt\":%d,\"ok\":%b,\"status\":%d,\"expected_body_bytes\":%d,"
            + "\"read_body_bytes\":%d,\"headers_ms\":%.6f,\"first_body_ms\":%.6f,"
            + "\"total_ms\":%.6f,\"goodput_mbps\":%s,\"sha256\":\"%s\",\"error\":%s}%n",
            attempt, error == null, status, expected, bytes, headers, firstBody, ms, goodput,
            HexFormat.of().formatHex(digest.digest()), error == null ? "null" : "\"" + error + "\"");
        return error == null;
    }

    public static void main(String[] args) {
        if (args.length < 1 || args.length > 3) throw new IllegalArgumentException("URL [repetitions] [timeoutMs]");
        URI target = URI.create(args[0]);
        if (!"http".equalsIgnoreCase(target.getScheme()) && !"https".equalsIgnoreCase(target.getScheme())) {
            throw new IllegalArgumentException("Expected HTTP or HTTPS");
        }
        int repetitions = args.length >= 2 ? Integer.parseInt(args[1]) : 1;
        int timeout = args.length >= 3 ? Integer.parseInt(args[2]) : 6000;
        if (repetitions < 1 || repetitions > 100 || timeout < 1 || timeout > 60000) {
            throw new IllegalArgumentException("Invalid repetitions or timeout");
        }
        boolean allOk = true;
        for (int i = 1; i <= repetitions; i++) {
            if (!measure(target, i, timeout)) allOk = false;
        }
        if (!allOk) System.exit(1);
    }
}
