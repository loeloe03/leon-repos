package spel.medina;

import android.app.Activity;
import android.content.ContentValues;
import android.content.Intent;
import android.content.res.AssetFileDescriptor;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.util.Base64;
import android.view.View;
import android.view.WindowManager;
import android.webkit.*;
import android.widget.Toast;
import android.content.pm.PackageManager;
import java.io.*;
import java.util.Arrays;

/** Toont het spel in een WebView en laat het meegebakken servertje draaien, zodat vrienden via de hotspot kunnen meedoen. */
public class MainActivity extends Activity {
    static final String MIC = "android.permission.RECORD_AUDIO"; static Server server; WebView web; long terug; PermissionRequest vraag;

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b); getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON); if (Build.VERSION.SDK_INT >= 28) { WindowManager.LayoutParams p = getWindow().getAttributes(); try { WindowManager.LayoutParams.class.getField("layoutInDisplayCutoutMode").setInt(p, 1); getWindow().setAttributes(p); } catch (Exception e) { } }
        try {
            if (server == null) { long v = getPackageManager().getPackageInfo(getPackageName(), 0).lastUpdateTime; final android.content.res.AssetManager as = getApplicationContext().getAssets(); Server s = new Server(new Server.Pagina() {
                public InputStream open() throws IOException { return as.open("medina.html", 2); }
                public long lengte() throws IOException { AssetFileDescriptor f = as.openFd("medina.html"); try { return f.getLength(); } finally { f.close(); } }
            }, "a" + v); s.start(8080); s.startVeilig(new File(getFilesDir(), "https.p12"), 8443); server = s; }
        } catch (Exception e) { Toast.makeText(this, "De server start niet: " + e.getMessage(), Toast.LENGTH_LONG).show(); return; }
        web = new WebView(this); web.setBackgroundColor(0xff0c1f1e); setContentView(web); WebSettings w = web.getSettings(); w.setJavaScriptEnabled(true); w.setDomStorageEnabled(true); w.setMediaPlaybackRequiresUserGesture(false); w.setAllowFileAccess(false); w.setAllowContentAccess(false); w.setTextZoom(100);
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, String url) { return !url.startsWith("http://localhost:" + server.poort + "/"); }
        });
        web.setWebChromeClient(new WebChromeClient() {      // microfoon voor de voicechat; alleen voor onze eigen pagina en alleen geluid
            @Override public void onPermissionRequest(final PermissionRequest r) { runOnUiThread(new Runnable() { public void run() { boolean eigen = ("http://localhost:" + server.poort).equals(String.valueOf(r.getOrigin()).replaceAll("/$", "")), mic = Arrays.asList(r.getResources()).contains(PermissionRequest.RESOURCE_AUDIO_CAPTURE); if (!eigen || !mic) { r.deny(); return; } if (checkSelfPermission(MIC) == PackageManager.PERMISSION_GRANTED) { r.grant(new String[]{PermissionRequest.RESOURCE_AUDIO_CAPTURE}); return; } if (vraag != null) vraag.deny(); vraag = r; requestPermissions(new String[]{MIC}, 7); } }); }
        }); web.addJavascriptInterface(new Brug(), "MedinaApp"); web.loadUrl("http://localhost:" + server.poort + "/");
    }
    @Override public void onRequestPermissionsResult(int c, String[] p, int[] g) { if (c != 7 || vraag == null) return; PermissionRequest r = vraag; vraag = null; if (g.length > 0 && g[0] == PackageManager.PERMISSION_GRANTED) r.grant(new String[]{PermissionRequest.RESOURCE_AUDIO_CAPTURE}); else r.deny(); }
    @Override public void onWindowFocusChanged(boolean f) { super.onWindowFocusChanged(f); if (f) getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_STABLE); }
    @Override protected void onPause() { super.onPause(); if (web != null) web.onPause(); }
    @Override protected void onResume() { super.onResume(); if (web != null) web.onResume(); }
    @Override protected void onDestroy() { if (web != null) { web.destroy(); web = null; } if (isFinishing() && server != null) { server.stop(); server = null; } super.onDestroy(); }
    @Override public void onBackPressed() { long t = System.currentTimeMillis(); if (t - terug < 2500) finish(); else { terug = t; Toast.makeText(this, "Nog een keer om te stoppen", Toast.LENGTH_SHORT).show(); } }

    class Brug {
        /** auto draait mee met de sensor, ook als automatisch draaien op de telefoon uit staat */
        @JavascriptInterface public void stand(final String k) { runOnUiThread(new Runnable() { public void run() { setRequestedOrientation("dwars".equals(k) ? 6 : "recht".equals(k) ? 7 : 10); } }); }
        @JavascriptInterface public void hotspot() { runOnUiThread(new Runnable() { public void run() { String[][] k = {{"com.android.settings", "com.android.settings.TetherSettings"}, {"com.android.settings", "com.android.settings.Settings$TetherSettingsActivity"}}; for (String[] a : k) try { startActivity(new Intent().setClassName(a[0], a[1])); return; } catch (Exception e) { } try { startActivity(new Intent(android.provider.Settings.ACTION_WIRELESS_SETTINGS)); } catch (Exception e) { } } }); }
        /** foto in de galerij zetten (Android 10 en nieuwer: geen toestemming nodig) */
        @JavascriptInterface public boolean foto(String b64) {
            if (Build.VERSION.SDK_INT < 29) return false; try { byte[] d = Base64.decode(b64, Base64.DEFAULT); ContentValues c = new ContentValues(); c.put("_display_name", "medina-" + System.currentTimeMillis() + ".jpg"); c.put("mime_type", "image/jpeg"); c.put("relative_path", "Pictures/Medina"); Uri u = getContentResolver().insert(android.provider.MediaStore.Images.Media.EXTERNAL_CONTENT_URI, c); OutputStream o = getContentResolver().openOutputStream(u); o.write(d); o.close(); return true; } catch (Exception e) { return false; }
        }
    }
}
