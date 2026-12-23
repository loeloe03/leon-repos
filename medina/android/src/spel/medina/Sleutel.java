package spel.medina;

import java.io.*;
import java.math.BigInteger;
import java.nio.charset.Charset;
import java.security.*;
import java.security.cert.*;
import java.text.SimpleDateFormat;
import java.util.*;
import javax.net.ssl.*;

/** Maakt op de telefoon zelf één keer een sleutel met zelfondertekend certificaat. Alleen op een https-pagina geeft een iPhone de microfoon vrij. */
class Sleutel {
    static byte[] stuk(int soort, byte[]... d) throws IOException {
        ByteArrayOutputStream in = new ByteArrayOutputStream(); for (byte[] x : d) in.write(x); byte[] b = in.toByteArray(); ByteArrayOutputStream o = new ByteArrayOutputStream(); o.write(soort);
        if (b.length < 128) o.write(b.length); else if (b.length < 256) { o.write(0x81); o.write(b.length); } else { o.write(0x82); o.write(b.length >> 8); o.write(b.length); } o.write(b); return o.toByteArray();
    }
    static final byte[] RSA_SHA256 = {0x30, 0x0d, 0x06, 0x09, 0x2a, (byte) 0x86, 0x48, (byte) 0x86, (byte) 0xf7, 0x0d, 0x01, 0x01, 0x0b, 0x05, 0x00}, CN = {0x55, 0x04, 0x03}, SAN = {0x55, 0x1d, 0x11}, EKU = {0x55, 0x1d, 0x25}, TLSSERVER = {0x2b, 0x06, 0x01, 0x05, 0x05, 0x07, 0x03, 0x01};
    static byte[] tijd(long t) throws IOException { SimpleDateFormat f = new SimpleDateFormat("yyMMddHHmmss'Z'", Locale.ROOT); f.setTimeZone(TimeZone.getTimeZone("UTC")); return stuk(0x17, f.format(new Date(t)).getBytes(Charset.forName("US-ASCII"))); }

    static X509Certificate certificaat(KeyPair k) throws Exception {
        long nu = System.currentTimeMillis(), dag = 86400000L; byte[] naam = stuk(0x30, stuk(0x31, stuk(0x30, stuk(6, CN), stuk(0x0c, "Medina op deze telefoon".getBytes("UTF-8")))));
        byte[] extra = stuk(0xa3, stuk(0x30, stuk(0x30, stuk(6, SAN), stuk(4, stuk(0x30, stuk(0x82, "medina.local".getBytes("US-ASCII"))))), stuk(0x30, stuk(6, EKU), stuk(4, stuk(0x30, stuk(6, TLSSERVER))))));
        byte[] t = stuk(0x30, stuk(0xa0, stuk(2, new byte[]{2})), stuk(2, new BigInteger(63, new SecureRandom()).add(BigInteger.ONE).toByteArray()), RSA_SHA256, naam, stuk(0x30, tijd(nu - 2 * dag), tijd(nu + 800 * dag)), naam, k.getPublic().getEncoded(), extra);
        Signature s = Signature.getInstance("SHA256withRSA"); s.initSign(k.getPrivate()); s.update(t); byte[] h = s.sign(), hb = new byte[h.length + 1]; System.arraycopy(h, 0, hb, 1, h.length);
        return (X509Certificate) CertificateFactory.getInstance("X.509").generateCertificate(new ByteArrayInputStream(stuk(0x30, t, RSA_SHA256, stuk(3, hb))));
    }

    /** bestand: eigen opslag van de app; dezelfde sleutel blijft, dan hoeven vrienden maar één keer akkoord te geven. */
    static SSLContext maak(File f) throws Exception {
        char[] ww = "medina".toCharArray(); KeyStore ks = KeyStore.getInstance("PKCS12"); boolean ok = false;
        if (f != null && f.exists()) try { InputStream i = new FileInputStream(f); try { ks.load(i, ww); } finally { i.close(); } ((X509Certificate) ks.getCertificate("medina")).checkValidity(new Date(System.currentTimeMillis() + 7 * 86400000L)); ok = true; } catch (Exception e) { ks = KeyStore.getInstance("PKCS12"); }
        if (!ok) { KeyPairGenerator g = KeyPairGenerator.getInstance("RSA"); g.initialize(2048); KeyPair k = g.generateKeyPair(); ks.load(null, null); ks.setKeyEntry("medina", k.getPrivate(), ww, new java.security.cert.Certificate[]{certificaat(k)}); if (f != null) { OutputStream o = new FileOutputStream(f); try { ks.store(o, ww); } finally { o.close(); } } }
        KeyManagerFactory m = KeyManagerFactory.getInstance(KeyManagerFactory.getDefaultAlgorithm()); m.init(ks, ww); SSLContext c = SSLContext.getInstance("TLS"); c.init(m.getKeyManagers(), null, null); return c;
    }
}
