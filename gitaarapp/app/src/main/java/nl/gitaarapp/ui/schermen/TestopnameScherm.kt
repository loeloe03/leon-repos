package nl.gitaarapp.ui.schermen

import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.State
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import nl.gitaarapp.Onderdelen
import nl.gitaarapp.audio.Luisterwijze
import nl.gitaarapp.audio.Motorfase
import nl.gitaarapp.audio.Speelopdracht
import nl.gitaarapp.audio.Speelpositie
import nl.gitaarapp.audio.Weergave
import nl.gitaarapp.kern.geluid.SAMPLERATE
import nl.gitaarapp.kern.luisteren.IjkFase
import nl.gitaarapp.kern.luisteren.Strengheid
import nl.gitaarapp.kern.luisteren.Testopname
import nl.gitaarapp.kern.luisteren.Wav
import nl.gitaarapp.kern.maat.Bron
import nl.gitaarapp.oefenen.Oefenkeuze
import nl.gitaarapp.opslag.Testopnames
import nl.gitaarapp.ui.onderdelen.Deel
import nl.gitaarapp.ui.onderdelen.Hoofdknop
import nl.gitaarapp.ui.onderdelen.Houtkop
import nl.gitaarapp.ui.onderdelen.Iconen
import nl.gitaarapp.ui.onderdelen.Ijkkaart
import nl.gitaarapp.ui.onderdelen.Kaart
import nl.gitaarapp.ui.onderdelen.Keuzerij
import nl.gitaarapp.ui.onderdelen.Microfoonvraag
import nl.gitaarapp.ui.onderdelen.Nevenknop
import nl.gitaarapp.ui.onderdelen.Snarenpaneel
import nl.gitaarapp.ui.onderdelen.Zijmarge
import nl.gitaarapp.ui.onderdelen.rememberMicrofoonrecht
import nl.gitaarapp.ui.thema.Hout
import java.io.IOException
import java.util.Locale

data class Opnamestand(
    val neemtOp: Boolean = false,
    val metPatroon: Boolean = true,
    /** Tussen 0 en 1. */
    val gevuld: Float = 0f,
    val melding: String? = null,
)

/**
 * Korte opnames die de gebruiker zelf maakt en een label geeft, om de herkenning later op de eigen
 * gitaar af te stellen. Dit is de enige plek waar geluid bewaard wordt.
 */
class TestopnameModel(private val onderdelen: Onderdelen) : ViewModel() {
    private val _stand = MutableStateFlow(Opnamestand())
    val stand: StateFlow<Opnamestand> = _stand.asStateFlow()
    private val _bestanden = MutableStateFlow<List<Testopnames.Bestand>>(emptyList())
    val bestanden: StateFlow<List<Testopnames.Bestand>> = _bestanden.asStateFlow()
    val keuze = onderdelen.regie.keuze
    val motor = onderdelen.motor
    val ijking = onderdelen.luisterpost.ijking
    val magLuisteren = onderdelen.microfoonMag

    private var opname: Opname? = null
    private var wacht: Job? = null
    private var weergave: Weergave? = null

    private class Opname(val label: String, val metPatroon: Boolean) {
        /** Ruimte voor het aftellen erbij; dat valt er bij het bewaren af. */
        val samples = FloatArray((Testopname.MAXIMAAL_SECONDEN + AFTELRUIMTE) * SAMPLERATE)
        var eersteFrame = -1L

        @Volatile
        var aantal = 0

        fun schrijf(blok: FloatArray, n: Int, begin: Long) {
            if (eersteFrame < 0) eersteFrame = begin
            val past = minOf(n, samples.size - aantal)
            blok.copyInto(samples, aantal, 0, past)
            aantal += past
        }
    }

    init {
        ververs()
    }

    private fun ververs() {
        viewModelScope.launch { _bestanden.value = withContext(Dispatchers.IO) { onderdelen.testopnames.alle() } }
    }

    fun zetSoort(metPatroon: Boolean) = _stand.update { it.copy(metPatroon = metPatroon) }

    fun begin(label: String) {
        stopWeergave()
        motor.stop()
        val metPatroon = _stand.value.metPatroon
        val nieuw = Opname(label, metPatroon)
        opname = nieuw
        _stand.update { it.copy(neemtOp = true, gevuld = 0f, melding = null) }
        if (metPatroon) {
            // Zelfde weg als bij het oefenen, zodat de opname precies is wat de herkenning hoort.
            motor.meeschrijver = nieuw::schrijf
            val naar = onderdelen.uitgang.value
            val vertraging = onderdelen.bewaarplaats.nu.vertragingMs[naar.sleutel] ?: 0.0
            motor.speel(
                Speelopdracht(
                    keuze.value.patroon, keuze.value.schema.akkoorden,
                    luisterwijze = Luisterwijze(Strengheid.NORMAAL, naar.koptelefoon, vertraging),
                ),
            )
        } else {
            onderdelen.luisterpost.neemOp(bijFout = { breekAf("De microfoon doet het niet.") }, nieuw::schrijf)
        }
        wacht = viewModelScope.launch {
            while (true) {
                delay(100)
                if (metPatroon && !motor.stand.value.bezig) return@launch breekAf(motor.melding.value ?: "De opname is afgebroken.")
                val klaarOp = (beginInOpname(nieuw) ?: continue) + Testopname.MAXIMAAL_SECONDEN * SAMPLERATE
                _stand.update { it.copy(gevuld = (1f - (klaarOp - nieuw.aantal) / (Testopname.MAXIMAAL_SECONDEN * SAMPLERATE).toFloat()).coerceIn(0f, 1f)) }
                if (nieuw.aantal >= klaarOp || nieuw.aantal == nieuw.samples.size) return@launch bewaar()
            }
        }
    }

    /** Bij een patroon begint de opname een seconde voor tel 1. Null zolang tel 1 nog niet bekend is. */
    private fun beginInOpname(o: Opname): Int? {
        if (!o.metPatroon) return 0
        val telEen = motor.eersteTelInOpname() ?: return null
        return (telEen - o.eersteFrame - SAMPLERATE).toInt().coerceAtLeast(0)
    }

    fun bewaar() {
        val o = opname ?: return
        val begin = beginInOpname(o)
        val telEen = motor.eersteTelInOpname()
        val bpm = motor.stand.value.bpm
        val hoe = keuze.value
        val aantal = o.aantal
        stopOpname()
        if (begin == null || aantal - begin < SAMPLERATE) {
            _stand.update { it.copy(melding = "Te kort om te bewaren.") }
            return
        }
        val eind = minOf(aantal, begin + Testopname.MAXIMAAL_SECONDEN * SAMPLERATE)
        val label = if (o.metPatroon) {
            Testopname.MetPatroon(hoe.patroon, hoe.schema.akkoorden, bpm, telEen!! - o.eersteFrame - begin, o.label)
        } else {
            Testopname.Vrij(o.label)
        }
        viewModelScope.launch {
            val melding = try {
                withContext(Dispatchers.IO) { onderdelen.testopnames.bewaar(label, o.samples.copyOfRange(begin, eind), SAMPLERATE) }
                "Bewaard op je telefoon."
            } catch (e: IOException) {
                "Bewaren lukte niet. Is er nog ruimte vrij?"
            }
            _stand.update { it.copy(melding = melding) }
            ververs()
        }
    }

    fun breekAf(melding: String? = null) {
        if (opname == null) return
        stopOpname()
        _stand.update { it.copy(melding = melding) }
    }

    private fun stopOpname() {
        wacht?.cancel()
        wacht = null
        opname = null
        motor.meeschrijver = null
        motor.stop()
        motor.wisEindrapport()
        onderdelen.luisterpost.stop()
        _stand.update { it.copy(neemtOp = false, gevuld = 0f) }
    }

    fun speelAf(bestand: Testopnames.Bestand) {
        stopWeergave()
        motor.stop()
        viewModelScope.launch {
            val opname = withContext(Dispatchers.IO) { Wav.lees(bestand.bestand.readBytes()) }
            weergave = onderdelen.speler.speel(Afspeelbron(opname.samples)) { weergave = null }
        }
    }

    private fun stopWeergave() {
        weergave?.stop()
        weergave = null
    }

    fun verwijder(bestand: Testopnames.Bestand) {
        onderdelen.testopnames.verwijder(bestand)
        ververs()
    }

    fun exporteer(bestand: Testopnames.Bestand, naar: Uri, open: (Uri) -> java.io.OutputStream?) {
        viewModelScope.launch {
            val gelukt = try {
                withContext(Dispatchers.IO) { open(naar)?.use { onderdelen.testopnames.exporteer(bestand, it) } != null }
            } catch (e: IOException) {
                false
            }
            _stand.update { it.copy(melding = if (gelukt) "Geëxporteerd." else "Exporteren lukte niet.") }
        }
    }

    fun weg() {
        breekAf()
        stopWeergave()
    }

    fun slaIjkingOver() = onderdelen.luisterpost.slaIjkingOver()

    private class Afspeelbron(private val samples: FloatArray) : Bron {
        private var plek = 0

        override fun render(uit: FloatArray, frames: Int): Boolean {
            for (i in 0 until frames) uit[i] = samples.getOrElse(plek + i) { 0f }
            plek += frames
            return plek < samples.size
        }
    }

    private companion object {
        const val AFTELRUIMTE = 12
    }
}

@Composable
fun TestopnameScherm(model: TestopnameModel, terug: () -> Unit) {
    val stand by model.stand.collectAsStateWithLifecycle()
    val bestanden by model.bestanden.collectAsStateWithLifecycle()
    val keuze by model.keuze.collectAsStateWithLifecycle()
    val motor by model.motor.stand.collectAsStateWithLifecycle()
    val ijking by model.ijking.collectAsStateWithLifecycle()
    val recht = rememberMicrofoonrecht(model.magLuisteren)
    val positie = rememberPositie(model.motor, motor.fase == Motorfase.SPEELT && stand.neemtOp)
    val resolver = androidx.compose.ui.platform.LocalContext.current.contentResolver
    var teExporteren by remember { mutableStateOf<Testopnames.Bestand?>(null) }
    val kiezer = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("audio/wav")) { uri ->
        val bestand = teExporteren
        if (uri != null && bestand != null) model.exporteer(bestand, uri) { resolver.openOutputStream(it) }
        teExporteren = null
    }
    LifecycleResumeEffect(Unit) { onPauseOrDispose { model.weg() } }
    TestopnameInhoud(
        stand, bestanden, keuze, motor.bpm, positie, ijking.takeIf { stand.neemtOp }, terug,
        bijSoort = model::zetSoort, bijBegin = model::begin, bijStop = model::bewaar, bijSpeel = model::speelAf,
        bijWeg = model::verwijder, bijIjkingOver = model::slaIjkingOver,
        bijExport = {
            teExporteren = it
            kiezer.launch(it.bestand.name)
        },
        vraag = if (recht.verleend) null else ({ Microfoonvraag(recht, "Hier maak je zelf korte opnames van je gitaar. Alleen deze bewaart de app, op je telefoon.") }),
    )
}

@Composable
fun TestopnameInhoud(
    stand: Opnamestand,
    bestanden: List<Testopnames.Bestand>,
    keuze: Oefenkeuze,
    bpm: Int,
    positie: State<Speelpositie?>,
    ijking: IjkFase? = null,
    terug: () -> Unit = {},
    bijSoort: (Boolean) -> Unit = {},
    bijBegin: (String) -> Unit = {},
    bijStop: () -> Unit = {},
    bijSpeel: (Testopnames.Bestand) -> Unit = {},
    bijWeg: (Testopnames.Bestand) -> Unit = {},
    bijExport: (Testopnames.Bestand) -> Unit = {},
    bijIjkingOver: () -> Unit = {},
    vraag: (@Composable () -> Unit)? = null,
) {
    var label by rememberSaveable { mutableStateOf("") }
    val akkoorden = keuze.schema.akkoorden
    val maat by remember { derivedStateOf { positie.value?.maat } }
    Column(Modifier.fillMaxSize()) {
        Houtkop("Testopnames", terug = terug)
        if (stand.neemtOp && stand.metPatroon) {
            val akkoord = akkoorden[maxOf(maat ?: 0, 0) % akkoorden.size]
            Column(Modifier.fillMaxWidth().background(Hout.Palissander)) {
                Text(akkoord.naam, Modifier.padding(horizontal = Zijmarge), color = Hout.Vuren, style = MaterialTheme.typography.displayLarge)
                Snarenpaneel(keuze.patroon, akkoord, emptyMap(), { positie.value })
            }
        }
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
            vraag?.invoke()
            Column(Modifier.padding(Zijmarge), verticalArrangement = Arrangement.spacedBy(16.dp)) {
                if (stand.melding != null) Kaart(nadruk = true) { Text(stand.melding) }
                if (stand.neemtOp) {
                    if (ijking != null) Ijkkaart(ijking, bijOverslaan = bijIjkingOver)
                    else {
                        Text("Opname loopt", style = MaterialTheme.typography.headlineSmall)
                        LinearProgressIndicator({ stand.gevuld }, Modifier.fillMaxWidth())
                        Hoofdknop("Stop en bewaar", bijTik = bijStop)
                    }
                } else {
                    Text(
                        "Neem hoogstens 15 seconden op en schrijf erbij wat je speelde. Met die opnames is de herkenning op jouw gitaar af te stellen.",
                        style = MaterialTheme.typography.bodyLarge,
                    )
                    Keuzerij(listOf(true, false), stand.metPatroon, { if (it) "Met patroon" else "Vrij spelen" }, bijKeuze = bijSoort)
                    if (stand.metPatroon) Text("Patroon ${keuze.patroon.nr} met ${keuze.schema.naam} op $bpm bpm. Kies iets anders op het scherm Patronen.")
                    OutlinedTextField(
                        label, { label = it.take(40) }, Modifier.fillMaxWidth(), singleLine = true,
                        label = { Text(if (stand.metPatroon) "Bijzonderheden, bijvoorbeeld: met opzet te laat" else "Wat speel je?") },
                    )
                    Hoofdknop("Begin met opnemen", actief = vraag == null) { bijBegin(label) }
                    Bestandenlijst(bestanden, bijSpeel, bijExport, bijWeg)
                }
            }
        }
    }
}

@Composable
private fun Bestandenlijst(
    bestanden: List<Testopnames.Bestand>,
    bijSpeel: (Testopnames.Bestand) -> Unit,
    bijExport: (Testopnames.Bestand) -> Unit,
    bijWeg: (Testopnames.Bestand) -> Unit,
) {
    var weg by remember { mutableStateOf<Testopnames.Bestand?>(null) }
    if (bestanden.isEmpty()) return
    Deel("Bewaard") {
        for (b in bestanden) {
            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
            Row(Modifier.fillMaxWidth().heightIn(min = 60.dp), verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text(b.opname.naam.replace('-', ' '), style = MaterialTheme.typography.titleMedium)
                    val wat = (b.opname as? Testopname.MetPatroon)?.let { "Patroon ${it.patroon.nr}, ${it.akkoorden.joinToString(" ") { a -> a.naam }}, ${it.bpm} bpm" } ?: "Vrij"
                    Text("$wat · ${String.format(Locale.forLanguageTag("nl"), "%.1f", b.seconden)} s", style = MaterialTheme.typography.bodySmall)
                }
                IconButton({ bijSpeel(b) }) { Icon(Iconen.Speel, "Afspelen") }
                IconButton({ bijExport(b) }) { Icon(Iconen.Bewaar, "Exporteren als WAV") }
                IconButton({ weg = b }) { Icon(Iconen.Weg, "Verwijderen") }
            }
            if (weg == b) Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Nevenknop("Echt verwijderen") {
                    weg = null
                    bijWeg(b)
                }
                Nevenknop("Laat staan") { weg = null }
            }
        }
    }
}
