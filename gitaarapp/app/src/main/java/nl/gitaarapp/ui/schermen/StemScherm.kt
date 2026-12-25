package nl.gitaarapp.ui.schermen

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import nl.gitaarapp.Onderdelen
import nl.gitaarapp.kern.geluid.SAMPLERATE
import nl.gitaarapp.kern.inhoud.Instrument
import nl.gitaarapp.kern.inhoud.Noot
import nl.gitaarapp.kern.luisteren.Stemapparaat
import nl.gitaarapp.kern.luisteren.Stemstand
import nl.gitaarapp.ui.onderdelen.Houtkop
import nl.gitaarapp.ui.onderdelen.Kaart
import nl.gitaarapp.ui.onderdelen.Keuzerij
import nl.gitaarapp.ui.onderdelen.Deel
import nl.gitaarapp.ui.onderdelen.Microfoonvraag
import nl.gitaarapp.ui.onderdelen.Nevenknop
import nl.gitaarapp.ui.onderdelen.Zijmarge
import nl.gitaarapp.ui.onderdelen.rememberMicrofoonrecht
import nl.gitaarapp.ui.thema.Hout
import kotlin.math.abs
import kotlin.math.roundToInt

class StemModel(private val onderdelen: Onderdelen) : ViewModel() {
    private val _stand = MutableStateFlow<Stemstand?>(null)
    val stand: StateFlow<Stemstand?> = _stand.asStateFlow()

    private val _vastOp = MutableStateFlow<Int?>(null)
    val vastOp: StateFlow<Int?> = _vastOp.asStateFlow()

    val fout = onderdelen.luisterpost.fout
    val magLuisteren = onderdelen.microfoonMag

    fun begin() {
        if (!magLuisteren()) return
        onderdelen.motor.stop()
        val stemmer = Stemapparaat(SAMPLERATE)
        onderdelen.luisterpost.neemOp(bijFout = { _stand.value = null }) { samples, aantal, _ ->
            // Hier, op de opnamethread: het stemapparaat is niet voor twee threads tegelijk.
            if (stemmer.vastOp != _vastOp.value) stemmer.vastOp = _vastOp.value
            _stand.value = stemmer.voegToe(samples, aantal)
        }
    }

    fun einde() {
        onderdelen.luisterpost.stop()
        _stand.value = null
    }

    fun zetVast(snaar: Int?) {
        _vastOp.value = snaar
    }

    fun laatHoren(snaar: Int) {
        einde()
        onderdelen.motor.laatHoren(listOf(Instrument.AKOESTISCH.open(snaar)))
    }
}

@Composable
fun StemScherm(model: StemModel, terug: () -> Unit) {
    val stand by model.stand.collectAsStateWithLifecycle()
    val vastOp by model.vastOp.collectAsStateWithLifecycle()
    val fout by model.fout.collectAsStateWithLifecycle()
    val recht = rememberMicrofoonrecht(model.magLuisteren)
    LifecycleResumeEffect(recht.verleend) {
        model.begin()
        onPauseOrDispose { model.einde() }
    }
    StemInhoud(stand, vastOp, fout, terug, model::zetVast, model::begin) {
        if (!recht.verleend) Microfoonvraag(recht, "Het stemapparaat luistert naar de snaar die je aanslaat.")
    }
}

@Composable
fun StemInhoud(
    stand: Stemstand?,
    vastOp: Int?,
    fout: Boolean = false,
    terug: () -> Unit = {},
    bijVast: (Int?) -> Unit = {},
    opnieuw: () -> Unit = {},
    vraag: @Composable () -> Unit = {},
) {
    Column(Modifier.fillMaxSize()) {
        Houtkop("Stemmen", terug = terug) {
            Meter(stand, vastOp)
        }
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
            vraag()
            Column(Modifier.padding(Zijmarge), verticalArrangement = Arrangement.spacedBy(18.dp)) {
                if (fout) Kaart(nadruk = true) {
                    Text("De microfoon doet het niet. Misschien gebruikt een andere app hem.")
                    Nevenknop("Probeer opnieuw", bijTik = opnieuw)
                }
                Text(
                    if (vastOp == null) "Sla een losse snaar aan. De app herkent zelf welke het is." else "Vast op snaar $vastOp. Handig als een snaar ver uit de toon is.",
                    style = MaterialTheme.typography.bodyLarge,
                )
                Deel("Snaar") {
                    Keuzerij(listOf(null, 6, 5, 4, 3, 2, 1), vastOp, { it?.let { s -> "$s  ${Noot.naam(Instrument.AKOESTISCH.open(s))}" } ?: "Vanzelf" }, bijKeuze = bijVast)
                }
            }
        }
    }
}

@Composable
private fun Meter(stand: Stemstand?, vastOp: Int?) {
    Column(Modifier.fillMaxWidth().padding(start = Zijmarge, end = Zijmarge, bottom = 18.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        val snaar = stand?.snaar ?: vastOp
        Text(
            snaar?.let { Noot.naam(Instrument.AKOESTISCH.open(it)) } ?: "–",
            color = Hout.Vuren, style = MaterialTheme.typography.displayLarge,
        )
        Text(snaar?.let { "snaar $it" } ?: "wacht op een snaar", color = Hout.Vuren.copy(alpha = 0.85f), style = MaterialTheme.typography.titleMedium)
        Canvas(Modifier.fillMaxWidth().height(96.dp).clearAndSetSemantics { }) {
            // Van -50 tot +50 cent. Het blok in het midden is "goed".
            fun x(cent: Double) = size.width * (0.5f + (cent.coerceIn(-50.0, 50.0) / 108.0).toFloat())
            val midden = size.height * 0.55f
            drawLine(Hout.Omwonden, Offset(x(-50.0), midden), Offset(x(50.0), midden), 3.dp.toPx())
            drawLine(Hout.Turquoise.copy(alpha = 0.5f), Offset(x(-Stemstand.GOED_CENT), midden), Offset(x(Stemstand.GOED_CENT), midden), 34.dp.toPx())
            for (c in -50..50 step 10) {
                val h = if (c == 0) 24.dp.toPx() else 9.dp.toPx()
                drawLine(Hout.Vuren.copy(alpha = 0.8f), Offset(x(c.toDouble()), midden - h), Offset(x(c.toDouble()), midden + h), 2.dp.toPx())
            }
            if (stand != null) {
                val kleur = if (stand.goed) Hout.Turquoise else Hout.VurenLicht
                drawLine(kleur, Offset(x(stand.cent), 4.dp.toPx()), Offset(x(stand.cent), size.height - 4.dp.toPx()), 7.dp.toPx(), StrokeCap.Round)
            }
        }
        FlowRow(
            Modifier.fillMaxWidth().semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite },
            itemVerticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Text(
                stand?.advies ?: " ", Modifier.padding(end = 20.dp), color = if (stand?.goed == true) Hout.Turquoise else Hout.Vuren,
                style = MaterialTheme.typography.headlineLarge,
            )
            if (stand != null) Text(cent(stand.cent), color = Hout.Vuren, style = MaterialTheme.typography.headlineSmall)
        }
    }
}

private fun cent(cent: Double): String {
    val rond = cent.roundToInt()
    return when {
        abs(cent) > 99 -> if (cent < 0) "veel te laag" else "veel te hoog"
        rond == 0 -> "0 cent"
        rond < 0 -> "${-rond} cent te laag"
        else -> "$rond cent te hoog"
    }
}
