package nl.gitaarapp.ui.schermen

import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import nl.gitaarapp.Onderdelen
import nl.gitaarapp.kern.luisteren.Strengheid
import nl.gitaarapp.kern.regels.LogboekFout
import nl.gitaarapp.kern.regels.Thema
import nl.gitaarapp.kern.regels.Voorkeuren
import nl.gitaarapp.ui.onderdelen.Deel
import nl.gitaarapp.ui.onderdelen.Houtkop
import nl.gitaarapp.ui.onderdelen.Kaart
import nl.gitaarapp.ui.onderdelen.Keuzerij
import nl.gitaarapp.ui.onderdelen.Nevenknop
import nl.gitaarapp.ui.onderdelen.Zijmarge
import java.io.IOException
import java.io.InputStream
import java.io.OutputStream
import java.time.LocalDate

class InstellingenModel(private val onderdelen: Onderdelen) : ViewModel() {
    val voorkeuren = onderdelen.bewaarplaats.voorkeuren
    private val _melding = MutableStateFlow<String?>(null)
    val melding: StateFlow<String?> = _melding.asStateFlow()

    fun wijzig(verandering: (Voorkeuren) -> Voorkeuren) {
        viewModelScope.launch { onderdelen.bewaarplaats.wijzig(verandering) }
    }

    fun exporteer(open: () -> OutputStream?) = metMelding {
        val tekst = onderdelen.bewaarplaats.exporteer()
        withContext(Dispatchers.IO) { open()?.use { it.write(tekst.encodeToByteArray()) } ?: throw IOException() }
        "Logboek geëxporteerd."
    }

    fun importeer(open: () -> InputStream?) = metMelding {
        val tekst = withContext(Dispatchers.IO) { open()?.use { it.readBytes().decodeToString() } ?: throw IOException() }
        when (val aantal = onderdelen.bewaarplaats.importeer(tekst)) {
            0 -> "Alle sessies uit dit bestand stonden er al."
            1 -> "1 sessie toegevoegd."
            else -> "$aantal sessies toegevoegd."
        }
    }

    private fun metMelding(werk: suspend () -> String) {
        viewModelScope.launch {
            _melding.value = try {
                werk()
            } catch (e: LogboekFout) {
                e.message
            } catch (e: IOException) {
                "Het bestand kon niet worden geopend. Er is niets veranderd."
            }
        }
    }
}

@Composable
fun InstellingenScherm(model: InstellingenModel, versie: String, terug: () -> Unit, naarIjken: () -> Unit, naarTestopnames: () -> Unit) {
    val voorkeuren by model.voorkeuren.collectAsStateWithLifecycle()
    val melding by model.melding.collectAsStateWithLifecycle()
    val resolver = LocalContext.current.contentResolver
    val bewaren = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("application/json")) { uri: Uri? ->
        if (uri != null) model.exporteer { resolver.openOutputStream(uri, "wt") }
    }
    val openen = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri: Uri? ->
        if (uri != null) model.importeer { resolver.openInputStream(uri) }
    }
    InstellingenInhoud(
        voorkeuren ?: Voorkeuren(), melding, versie, terug, model::wijzig, naarIjken, naarTestopnames,
        bijExport = { bewaren.launch("gitaarapp-logboek-${LocalDate.now()}.json") },
        // Sommige bestandsbeheerders geven JSON een ander type mee, dus alles mag gekozen worden.
        bijImport = { openen.launch(arrayOf("application/json", "text/*", "application/octet-stream")) },
    )
}

@Composable
fun InstellingenInhoud(
    voorkeuren: Voorkeuren,
    melding: String?,
    versie: String,
    terug: () -> Unit = {},
    bijWijziging: ((Voorkeuren) -> Voorkeuren) -> Unit = {},
    naarIjken: () -> Unit = {},
    naarTestopnames: () -> Unit = {},
    bijExport: () -> Unit = {},
    bijImport: () -> Unit = {},
) {
    Column(Modifier.fillMaxSize()) {
        Houtkop("Instellingen", terug = terug)
        Column(
            Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = Zijmarge, vertical = 18.dp),
            verticalArrangement = Arrangement.spacedBy(28.dp),
        ) {
            if (melding != null) Kaart(Modifier.semantics { liveRegion = LiveRegionMode.Polite }, nadruk = true) { Text(melding) }
            Deel("Luisteren") {
                Text("Hoe precies moet je op de tel zitten?")
                Keuzerij(Strengheid.entries, voorkeuren.strengheid, { it.naam }) { bijWijziging { v -> v.copy(strengheid = it) } }
                Text(
                    "Goed is tot ${voorkeuren.strengheid.goedMs.toInt()} ms ernaast. Zonder koptelefoon geldt altijd Ruim, omdat je dan op beeld speelt.",
                    style = MaterialTheme.typography.bodySmall,
                )
                Nevenknop("Vertraging ijken", bijTik = naarIjken)
                Nevenknop("Testopnames", bijTik = naarTestopnames)
            }
            Deel("Thema") {
                Keuzerij(Thema.entries, voorkeuren.thema, { it.naam }) { bijWijziging { v -> v.copy(thema = it) } }
            }
            Deel("Logboek") {
                Text("Exporteer af en toe een kopie. Met dat bestand krijg je alles terug op een andere telefoon of na opnieuw installeren.")
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    Nevenknop("Exporteren", bijTik = bijExport)
                    Nevenknop("Importeren", bijTik = bijImport)
                }
            }
            Deel("Over deze app") {
                Text("Versie $versie. Alles blijft op je telefoon; de app heeft geen internet.")
                Text("Lettertypen Zilla Slab en Figtree, onder de SIL Open Font License.", style = MaterialTheme.typography.bodySmall)
            }
        }
    }
}
