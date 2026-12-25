package nl.gitaarapp.ui.onderdelen

import android.Manifest
import android.app.Activity
import android.content.Context
import android.content.ContextWrapper
import android.content.Intent
import android.net.Uri
import android.provider.Settings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Stable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.core.app.ActivityCompat
import androidx.lifecycle.compose.LifecycleResumeEffect

@Stable
class Microfoonrecht(verleend: Boolean, geweigerd: Boolean) {
    var verleend by mutableStateOf(verleend)
        internal set

    /** Android vraagt het niet meer; alleen de instellingen van de telefoon helpen nog. */
    var definitiefGeweigerd by mutableStateOf(geweigerd)
        internal set
    internal var vraag: (() -> Unit) -> Unit = {}

    /** Vraagt het recht als dat nodig is en voert daarna [bijJa] uit. */
    fun metMicrofoon(bijJa: () -> Unit) = if (verleend) bijJa() else vraag(bijJa)
}

@Composable
fun rememberMicrofoonrecht(mag: () -> Boolean): Microfoonrecht {
    val context = LocalContext.current
    var definitief by rememberSaveable { mutableStateOf(false) }
    val recht = remember { Microfoonrecht(mag(), definitief) }
    var daarna by remember { mutableStateOf<(() -> Unit)?>(null) }
    val vrager = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { ja ->
        recht.verleend = ja
        if (!ja) {
            val activity = context.zoekActivity()
            definitief = activity != null && !ActivityCompat.shouldShowRequestPermissionRationale(activity, Manifest.permission.RECORD_AUDIO)
            recht.definitiefGeweigerd = definitief
        } else {
            daarna?.invoke()
        }
        daarna = null
    }
    recht.vraag = { bijJa ->
        daarna = bijJa
        vrager.launch(Manifest.permission.RECORD_AUDIO)
    }
    // Terug uit de instellingen van de telefoon kan het intussen wel mogen.
    LifecycleResumeEffect(Unit) {
        recht.verleend = mag()
        onPauseOrDispose { }
    }
    return recht
}

/** Uitleg en knop voor schermen die niets kunnen zonder microfoon. */
@Composable
fun Microfoonvraag(recht: Microfoonrecht, waarvoor: String, modifier: Modifier = Modifier) {
    val context = LocalContext.current
    Kaart(modifier.padding(Zijmarge), nadruk = true) {
        Text("Hiervoor moet de app meeluisteren", style = MaterialTheme.typography.titleLarge)
        Text("$waarvoor Het geluid wordt meteen verwerkt en niet bewaard. De app heeft geen internet.")
        if (recht.definitiefGeweigerd) {
            Text("Je hebt de microfoon eerder geweigerd. Zet hem aan bij Rechten in de instellingen van je telefoon.")
            Hoofdknop("Open instellingen") {
                context.startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", context.packageName, null)))
            }
        } else {
            Hoofdknop("Microfoon toestaan") { recht.metMicrofoon { } }
        }
    }
}

private tailrec fun Context.zoekActivity(): Activity? = when (this) {
    is Activity -> this
    is ContextWrapper -> baseContext.zoekActivity()
    else -> null
}
