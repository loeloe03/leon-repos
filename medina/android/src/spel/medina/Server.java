package spel.medina;

import java.io.*;
import java.net.*;
import java.nio.charset.Charset;
import java.security.MessageDigest;
import java.util.*;
import java.util.concurrent.*;

/** Klein servertje voor samen spelen op een hotspot: geeft het spel als webpagina en stuurt berichten door tussen spelers.
 *  Zonder Android te gebruiken: java Server.java medina.html [poort] */
public class Server {
    public interface Pagina { InputStream open() throws IOException; long lengte() throws IOException; }
    static final Charset U = Charset.forName("UTF-8");
    static final int MAX = 8, GROOT = 16384; static final java.security.SecureRandom TOEVAL = new java.security.SecureRandom();
    final Pagina pagina; final String versie; ServerSocket ss, sv; public int poort, veilig; int volgende = 1;
    final Map<Integer, Speler> spelers = new ConcurrentHashMap<Integer, Speler>();

    public Server(Pagina p, String versie) { pagina = p; this.versie = "\"" + versie + "\""; }

    public int start(int vanaf) throws IOException {
        for (int k = 0; ; k++) try { ss = new ServerSocket(); ss.setReuseAddress(true); ss.bind(new InetSocketAddress(vanaf + k), 32); break; } catch (IOException e) { ss = null; if (k > 8) throw e; }
        poort = ss.getLocalPort(); final ServerSocket d = ss; draad(new Runnable() { public void run() { luister(d); } }, "medina-deur"); return poort;
    }
    /** zelfde spel, maar over https: nodig voor de microfoon van gasten. Lukt dat niet, dan werkt de rest gewoon door. */
    public void startVeilig(final File sleutel, final int vanaf) {
        draad(new Runnable() { public void run() { try { javax.net.ssl.SSLServerSocketFactory f = Sleutel.maak(sleutel).getServerSocketFactory(); for (int k = 0; ; k++) try { ServerSocket s = f.createServerSocket(); s.setReuseAddress(true); s.bind(new InetSocketAddress(vanaf + k), 32); sv = s; break; } catch (IOException e) { if (k > 8) throw e; } if (ss == null || ss.isClosed()) { sv.close(); return; } veilig = sv.getLocalPort(); luister(sv); } catch (Exception e) { System.err.println("geen https: " + e); } } }, "medina-veilig");
    }
    public void stop() { try { ss.close(); if (sv != null) sv.close(); } catch (IOException e) { } for (Speler s : spelers.values()) s.dicht(); }
    static Thread draad(Runnable r, String n) { Thread t = new Thread(r, n); t.setDaemon(true); t.start(); return t; }

    void luister(final ServerSocket ss) { while (!ss.isClosed()) try { final Socket s = ss.accept(); draad(new Runnable() { public void run() { try { bedien(s); } catch (Exception e) { } finally { try { s.close(); } catch (IOException e) { } } } }, "medina-bezoek"); } catch (IOException e) { if (ss.isClosed()) return; } }

    static String regel(InputStream in) throws IOException { StringBuilder b = new StringBuilder(); int c; while ((c = in.read()) >= 0) { if (c == '\n') break; if (c != '\r') b.append((char) c); if (b.length() > 8000) throw new IOException("te lang"); } if (c < 0 && b.length() == 0) return null; return b.toString(); }

    void bedien(Socket s) throws Exception {
        s.setTcpNoDelay(true); s.setSoTimeout(20000); InputStream in = new BufferedInputStream(s.getInputStream(), 8192); OutputStream uit = new BufferedOutputStream(s.getOutputStream(), 65536);
        for (;;) {
            String r = regel(in); if (r == null || r.length() == 0) return; String[] d = r.split(" "); Map<String, String> h = new HashMap<String, String>(); String l;
            while ((l = regel(in)) != null && l.length() > 0) { int i = l.indexOf(':'); if (i > 0) h.put(l.substring(0, i).trim().toLowerCase(Locale.ROOT), l.substring(i + 1).trim()); if (h.size() > 100) return; }
            if (d.length > 1 && d[0].equals("POST") && d[1].startsWith("/zend?")) { if (!zend(in, uit, h, d[1].substring(6))) return; continue; }
            if (d.length < 2 || !(d[0].equals("GET") || d[0].equals("HEAD"))) { kop(uit, "405 Method Not Allowed", "text/plain", 0, "Connection: close\r\n"); uit.flush(); return; }
            String p = d[1]; int v = p.indexOf('?'); if (v >= 0) p = p.substring(0, v);
            if (p.equals("/ws")) { if ("websocket".equalsIgnoreCase(h.get("upgrade"))) ws(s, in, uit, h); return; }
            if (p.equals("/stroom")) { stroom(s, uit, h); return; }
            if (p.equals("/info")) { byte[] b = info().getBytes(U); kop(uit, "200 OK", "application/json; charset=utf-8", b.length, "Cache-Control: no-store\r\n"); if (d[0].equals("GET")) uit.write(b); }
            else if (p.equals("/") || p.equals("/index.html")) {
                if (versie.equals(h.get("if-none-match"))) { uit.write(("HTTP/1.1 304 Not Modified\r\nETag: " + versie + "\r\nContent-Length: 0\r\n\r\n").getBytes(U)); }
                else { kop(uit, "200 OK", "text/html; charset=utf-8", pagina.lengte(), "Cache-Control: no-cache\r\nETag: " + versie + "\r\n"); if (d[0].equals("GET")) { InputStream f = pagina.open(); try { byte[] b = new byte[65536]; int n; while ((n = f.read(b)) > 0) uit.write(b, 0, n); } finally { f.close(); } } }
            } else { byte[] b = "Niet gevonden".getBytes(U); kop(uit, "404 Not Found", "text/plain; charset=utf-8", b.length, ""); if (d[0].equals("GET")) uit.write(b); }
            uit.flush(); if ("close".equalsIgnoreCase(h.get("connection"))) return;
        }
    }
    static void kop(OutputStream o, String st, String type, long n, String extra) throws IOException { o.write(("HTTP/1.1 " + st + "\r\nContent-Type: " + type + "\r\nContent-Length: " + n + "\r\nX-Content-Type-Options: nosniff\r\n" + extra + "\r\n").getBytes(U)); }

    String info() { StringBuilder b = new StringBuilder("{\"medina\":1,\"n\":" + spelers.size() + ",\"adres\":["); int i = 0; for (String a : adressen()) b.append(i++ > 0 ? "," : "").append("\"http://").append(a).append(':').append(poort).append('"'); b.append("],\"veilig\":["); i = 0; if (veilig > 0) for (String a : adressen()) b.append(i++ > 0 ? "," : "").append("\"https://").append(a).append(':').append(veilig).append('"'); return b.append("]}").toString(); }

    /** eigen adressen op wifi en hotspot; de hotspot eerst, mobiel internet niet */
    public static List<String> adressen() {
        final List<String[]> l = new ArrayList<String[]>(); try { for (NetworkInterface n : Collections.list(NetworkInterface.getNetworkInterfaces())) { if (!n.isUp() || n.isLoopback() || n.isPointToPoint()) continue; String m = n.getName().toLowerCase(Locale.ROOT); if (m.matches("(rmnet|ccmni|pdp|dummy|tun|clat|v4-|docker|veth).*")) continue; for (InetAddress a : Collections.list(n.getInetAddresses())) if (a instanceof Inet4Address && a.isSiteLocalAddress()) { String ip = a.getHostAddress(); int r = m.matches("(ap|swlan|softap|wlan1|wigig).*") || ip.endsWith(".1") ? 0 : m.startsWith("wlan") ? 1 : 2; l.add(new String[]{r + ip, ip}); } } } catch (SocketException e) { }
        Collections.sort(l, new Comparator<String[]>() { public int compare(String[] a, String[] b) { return a[0].compareTo(b[0]); } }); List<String> o = new ArrayList<String>(); for (String[] a : l) o.add(a[1]); return o;
    }

    // ---------------------------------------------------------------- WebSocket: doorgeefluik
    void ws(Socket s, InputStream in, OutputStream uit, Map<String, String> h) throws Exception {
        String o = h.get("origin"), k = h.get("sec-websocket-key"); if (k == null || o == null || !eigen(o, h)) { kop(uit, "403 Forbidden", "text/plain", 0, "Connection: close\r\n"); uit.flush(); return; }      // alleen pagina's van dit servertje zelf
        byte[] sha = MessageDigest.getInstance("SHA-1").digest((k + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").getBytes(U)); uit.write(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: " + b64(sha) + "\r\n\r\n").getBytes(U)); uit.flush();
        Speler me = welkom(s, uit, false); if (me == null) { uit.write(frame(1, "0|{\"k\":\"vol\"}".getBytes(U))); uit.write(frame(8, new byte[0])); uit.flush(); return; }
        try {
            ByteArrayOutputStream deel = new ByteArrayOutputStream(); int soort = 0; DataInputStream di = new DataInputStream(in);
            for (;;) {
                int a = di.readUnsignedByte(), b = di.readUnsignedByte(), op = a & 15; long n = b & 127; if (n == 126) n = di.readUnsignedShort(); else if (n == 127) n = di.readLong(); if ((b & 128) == 0 || n < 0 || n + deel.size() > GROOT) return; byte[] m = new byte[4]; di.readFully(m); byte[] d = new byte[(int) n]; di.readFully(d); for (int i = 0; i < d.length; i++) d[i] ^= m[i & 3];
                if (op == 8) return; if (op == 9) { me.rauw(frame(10, d)); continue; } if (op == 10) continue; if (op != 0) { soort = op; deel.reset(); } deel.write(d); if ((a & 128) == 0) continue; if (soort != 1) { deel.reset(); continue; }
                String t = new String(deel.toByteArray(), U); deel.reset(); door(me, t);
            }
        } finally { vertrek(me); }
    }
    static boolean eigen(String o, Map<String, String> h) { return o != null && (o.equalsIgnoreCase("http://" + h.get("host")) || o.equalsIgnoreCase("https://" + h.get("host"))); }
    synchronized Speler welkom(Socket s, OutputStream uit, boolean stroom) { if (spelers.size() >= MAX) return null; StringBuilder nu = new StringBuilder(); for (Integer i : spelers.keySet()) nu.append(nu.length() > 0 ? "," : "").append(i); Speler me = new Speler(volgende++, s, uit, stroom); me.stuur("0|{\"k\":\"welkom\",\"id\":" + me.id + ",\"s\":\"" + me.sleutel + "\",\"nu\":[" + nu + "]}"); spelers.put(me.id, me); alle(me.id, "0|{\"k\":\"nieuw\",\"id\":" + me.id + "}"); return me; }
    void vertrek(Speler me) { if (spelers.remove(me.id) == null) return; me.dicht(); alle(me.id, "0|{\"k\":\"weg\",\"id\":" + me.id + "}"); }
    void door(Speler me, String t) { if (t.startsWith("@")) { int i = t.indexOf('|'); if (i < 2) return; try { Speler q = spelers.get(Integer.parseInt(t.substring(1, i))); if (q != null) q.stuur(me.id + "|" + t.substring(i + 1)); } catch (NumberFormatException e) { } } else alle(me.id, me.id + "|" + t); }

    // ---------------------------------------------------------------- reserveroute zonder WebSocket: Safari kan wss met een eigen certificaat weigeren
    void stroom(Socket s, OutputStream uit, Map<String, String> h) throws Exception {
        String site = h.get("sec-fetch-site"); if (h.get("origin") != null && !eigen(h.get("origin"), h) || site != null && !site.equals("same-origin")) { kop(uit, "403 Forbidden", "text/plain", 0, "Connection: close\r\n"); uit.flush(); return; }
        uit.write("HTTP/1.1 200 OK\r\nContent-Type: text/event-stream; charset=utf-8\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n".getBytes(U)); uit.flush(); Speler me = welkom(s, uit, true); if (me == null) { uit.write("data: 0|{\"k\":\"vol\"}\n\n".getBytes(U)); uit.flush(); return; }
        try { while (!s.isClosed() && System.currentTimeMillis() - me.gehoord < 15000) Thread.sleep(500); } finally { vertrek(me); }
    }
    boolean zend(InputStream in, OutputStream uit, Map<String, String> h, String sleutel) throws IOException {
        int n; try { n = Integer.parseInt(h.get("content-length")); } catch (NumberFormatException e) { n = -1; } if (n < 0 || n > GROOT * 4 || !eigen(h.get("origin"), h)) { kop(uit, "400 Bad Request", "text/plain", 0, "Connection: close\r\n"); uit.flush(); return false; }
        byte[] b = new byte[n]; new DataInputStream(in).readFully(b); Speler me = null; for (Speler q : spelers.values()) if (q.stroom && q.sleutel.equals(sleutel)) me = q; if (me != null) { me.gehoord = System.currentTimeMillis(); for (String t : new String(b, U).split("\n")) if (t.length() > 0 && t.length() <= GROOT) door(me, t); }
        kop(uit, me == null ? "410 Gone" : "204 No Content", "text/plain", 0, ""); uit.flush(); return true;
    }
    void alle(int behalve, String t) { for (Speler s : spelers.values()) if (s.id != behalve) s.stuur(t); }
    static byte[] frame(int op, byte[] d) { int n = d.length, k = n < 126 ? 2 : 4; byte[] f = new byte[k + n]; f[0] = (byte) (128 | op); if (k == 2) f[1] = (byte) n; else { f[1] = 126; f[2] = (byte) (n >> 8); f[3] = (byte) n; } System.arraycopy(d, 0, f, k, n); return f; }
    static String b64(byte[] d) { String t = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"; StringBuilder b = new StringBuilder(); for (int i = 0; i < d.length; i += 3) { int v = (d[i] & 255) << 16 | (i + 1 < d.length ? (d[i + 1] & 255) << 8 : 0) | (i + 2 < d.length ? d[i + 2] & 255 : 0); b.append(t.charAt(v >> 18)).append(t.charAt(v >> 12 & 63)).append(i + 1 < d.length ? t.charAt(v >> 6 & 63) : '=').append(i + 2 < d.length ? t.charAt(v & 63) : '='); } return b.toString(); }

    class Speler implements Runnable {
        final int id; final Socket s; final OutputStream uit; final BlockingQueue<byte[]> rij = new LinkedBlockingQueue<byte[]>(2000); final boolean stroom; final String sleutel = Long.toHexString(TOEVAL.nextLong()) + Long.toHexString(TOEVAL.nextLong()); volatile long gehoord = System.currentTimeMillis();
        Speler(int id, Socket s, OutputStream uit, boolean stroom) { this.id = id; this.s = s; this.uit = uit; this.stroom = stroom; draad(this, "medina-speler-" + id); }
        void stuur(String t) { rauw(stroom ? ("data: " + t.replace('\n', ' ').replace('\r', ' ') + "\n\n").getBytes(U) : frame(1, t.getBytes(U))); }
        void rauw(byte[] f) { if (!rij.offer(f)) dicht(); }      // te trage verbinding: opnieuw laten verbinden
        void dicht() { try { s.close(); } catch (IOException e) { } }
        public void run() { try { while (!s.isClosed()) { byte[] f = rij.poll(8, TimeUnit.SECONDS); if (f == null) f = stroom ? ":\n\n".getBytes(U) : frame(9, new byte[0]); uit.write(f); while ((f = rij.poll()) != null) uit.write(f); uit.flush(); } } catch (Exception e) { dicht(); } }
    }

    public static void main(String[] a) throws Exception {
        final File f = new File(a.length > 0 ? a[0] : "medina.html"); Server s = new Server(new Pagina() { public InputStream open() throws IOException { return new FileInputStream(f); } public long lengte() { return f.length(); } }, "v" + f.lastModified()); s.start(a.length > 1 ? Integer.parseInt(a[1]) : 8080); s.startVeilig(new File(f.getAbsoluteFile().getParentFile(), ".medina-https.p12"), s.poort + 363);
        System.out.println("Speel op deze computer: http://localhost:" + s.poort); for (String ip : adressen()) System.out.println("Vrienden op dezelfde wifi: http://" + ip + ":" + s.poort); Thread.currentThread().join();
    }
}
