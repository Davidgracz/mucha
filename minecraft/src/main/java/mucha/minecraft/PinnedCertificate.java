package mucha.minecraft;

import java.net.Socket;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.cert.CertificateException;
import java.security.cert.X509Certificate;
import java.util.HexFormat;
import java.util.Locale;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLEngine;
import javax.net.ssl.TrustManager;
import javax.net.ssl.X509ExtendedTrustManager;

/**
 * Ufa jednemu certyfikatowi: temu, którego odcisk SHA-256 podano w ustawieniach.
 *
 * <p>Mucha ma własny certyfikat, bez domeny i urzędu, więc nazwa i data ważności niczego tu nie mówią.
 * Rozszerzona klasa jest potrzebna, bo przy zwykłej Java sama dokłada sprawdzanie nazwy.
 */
final class PinnedCertificate extends X509ExtendedTrustManager {
    private final byte[] expected;

    PinnedCertificate(String fingerprint) {
        String hex = fingerprint.replaceAll("[:\\s]", "").toLowerCase(Locale.ROOT);
        if (!hex.matches("[0-9a-f]{64}")) {
            throw new IllegalArgumentException("Odcisk certyfikatu Muchy to SHA-256, czyli 64 znaki 0-9 i a-f");
        }
        expected = HexFormat.of().parseHex(hex);
    }

    SSLContext context() {
        try {
            SSLContext context = SSLContext.getInstance("TLS");
            context.init(null, new TrustManager[] {this}, null);
            return context;
        } catch (GeneralSecurityException error) {
            throw new IllegalStateException(error);
        }
    }

    private void check(X509Certificate[] chain) throws CertificateException {
        try {
            byte[] actual = MessageDigest.getInstance("SHA-256").digest(chain[0].getEncoded());
            if (MessageDigest.isEqual(actual, expected)) return;
        } catch (GeneralSecurityException error) {
            throw new CertificateException(error);
        }
        throw new CertificateException("inny certyfikat niż w ustawieniach");
    }

    @Override
    public void checkServerTrusted(X509Certificate[] chain, String type) throws CertificateException {
        check(chain);
    }

    @Override
    public void checkServerTrusted(X509Certificate[] chain, String type, Socket socket) throws CertificateException {
        check(chain);
    }

    @Override
    public void checkServerTrusted(X509Certificate[] chain, String type, SSLEngine engine) throws CertificateException {
        check(chain);
    }

    @Override
    public void checkClientTrusted(X509Certificate[] chain, String type) throws CertificateException {
        throw new CertificateException();
    }

    @Override
    public void checkClientTrusted(X509Certificate[] chain, String type, Socket socket) throws CertificateException {
        throw new CertificateException();
    }

    @Override
    public void checkClientTrusted(X509Certificate[] chain, String type, SSLEngine engine) throws CertificateException {
        throw new CertificateException();
    }

    @Override
    public X509Certificate[] getAcceptedIssuers() {
        return new X509Certificate[0];
    }
}
