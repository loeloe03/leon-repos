package nl.gitaarapp.ui.schermen

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import nl.gitaarapp.Onderdelen
import nl.gitaarapp.kern.geluid.SAMPLERATE
import nl.gitaarapp.kern.inhoud.Akkoord
import nl.gitaarapp.kern.inhoud.Akkoorden
import nl.gitaarapp.kern.luisteren.Aanslagcheck
import nl.gitaarapp.kern.luisteren.Akkoordcheck
import nl.gitaarapp.kern.luisteren.IjkFase
import nl.gitaarapp.kern.luisteren.Klankoordeel
import nl.gitaarapp.kern.luisteren.Klinkt
import nl.gitaarapp.ui.onderdelen.Akkoorddiagram
import nl.gitaarapp.ui.onderdelen.Hoofdknop
import nl.gitaarapp.ui.onderdelen.Houtkop
import nl.gitaarapp.ui.onderdelen.Ijkkaart
import nl.gitaarapp.ui.onderdelen.Kaart
import nl.gitaarapp.ui.onderdelen.Keuzerij
import nl.gitaarapp.ui.onderdelen.Microfoonvraag
import nl.gitaarapp.ui.onderdelen.Nevenknop
import nl.gitaarapp.ui.onderdelen.Zijmarge
import nl.gitaarapp.ui.onderdelen.rememberMicrofoonrecht

enum class Checkstap { KLAAR_OM_TE_BEGINNEN, SNAREN, SNAREN_GEDAAN, AANSLAG, AANSLAG_GEDAAN }

data class Checkstand(
    val akkoord: Akkoord = Akkoorden.alle.first(),
    val stap: Checkstap = Checkstap.KLAAR_OM_TE_BEGINNEN,
    val snaren: Map<Int, Klankoordeel> = emptyMap(),
    val aanslag: Map<Int, Klankoordeel> = emptyMap(),
) {
    val huidigeSnaar: Int? get() = if (stap == Checkstap.SNAREN) akkoord.snaren.firstOrNull { it !in snaren } else null
}

class AkkoordcheckModel(private val onderdelen: Onderdelen) : ViewModel() {
    private val _stand = MutableStateFlow(Checkstand())
    val stand: StateFlow<Checkstand> = _stand.asStateFlow()
    val ijking = onderdelen.luisterpost.ijking
    val fout = onderdelen.luisterpost.fout
    val magLuisteren = onderdelen.microfoonMag
    val motor = onderdelen.motor.stand

    fun kies(akkoord: Akkoord) {
        breekAf()
        _stand.value = Checkstand(akkoord)
    }

    fun beginSnaren() {
        onderdelen.motor.stop()
        val akkoord = _stand.value.akkoord
        _stand.value = Checkstand(akkoord, Checkstap.SNAREN)
        onderdelen.luisterpost.luister(bijFout = ::breekAf) { ruisvloer ->
            val check = Akkoordcheck(akkoord, SAMPLERATE, ruisvloer);
            { samples, aantal, _ ->
                val nieuw = check.voegToe(samples, aantal)
                if (nieuw.isNotEmpty()) _stand.update { s ->
                    if (s.stap != Checkstap.SNAREN) return@update s
                    val snaren = s.snaren + nieuw.associate { it.snaar to it.oordeel }
                    s.copy(snaren = snaren, stap = if (check.huidigeSnaar == null) Checkstap.SNAREN_GEDAAN else Checkstap.SNAREN)
                }
            }
        }
    }

    fun beginAanslag() {
        onderdelen.motor.stop()
        val akkoord = _stand.value.akkoord
        _stand.update { it.copy(stap = Checkstap.AANSLAG, aanslag = emptyMap()) }
        onderdelen.luisterpost.luister(bijFout = ::breekAf) { ruisvloer ->
            val check = Aanslagcheck(akkoord, SAMPLERATE, ruisvloer);
            { samples, aantal, _ ->
                val uit = check.voegToe(samples, aantal)
                if (uit != null) _stand.update { s ->
                    if (s.stap == Checkstap.AANSLAG) s.copy(stap = Checkstap.AANSLAG_GEDAAN, aanslag = uit.associate { it.snaar to it.oordeel }) else s
                }
            }
        }
    }

    /** Na de laatste snaar hoeft de microfoon niet open te blijven. */
    fun rust() = onderdelen.luisterpost.stop()

    fun slaIjkingOver() = onderdelen.luisterpost.slaIjkingOver()

    fun breekAf() {
        // Buiten de check kan een patroon meeluisteren; dat is niet van dit scherm.
        if (_stand.value.stap != Checkstap.SNAREN && _stand.value.stap != Checkstap.AANSLAG) return
        onderdelen.luisterpost.stop()
        _stand.update { s ->
            when (s.stap) {
                Checkstap.SNAREN -> Checkstand(s.akkoord)
                Checkstap.AANSLAG -> s.copy(stap = Checkstap.SNAREN_GEDAAN)
                else -> s
            }
        }
    }
}

@Composable
fun AkkoordcheckScherm(model: AkkoordcheckModel, terug: () -> Unit, naarWissels: (Akkoord) -> Unit) {
    val stand by model.stand.collectAsStateWithLifecycle()
    val ijking by model.ijking.collectAsStateWithLifecycle()
    val fout by model.fout.collectAsStateWithLifecycle()
    val recht = rememberMicrofoonrecht(model.magLuisteren)
    val motor by model.motor.collectAsStateWithLifecycle()
    // De metronoom zou door de check heen tikken.
    LaunchedEffect(motor.bezig) { if (motor.bezig) model.breekAf() }
    LifecycleResumeEffect(Unit) { onPauseOrDispose { model.breekAf() } }
    LifecycleResumeEffect(stand.stap) {
        if (stand.stap == Checkstap.SNAREN_GEDAAN || stand.stap == Checkstap.AANSLAG_GEDAAN) model.rust()
        onPauseOrDispose { }
    }
    AkkoordcheckInhoud(
        stand, ijking, fout, terug, model::kies, model::beginSnaren, model::beginAanslag, model::slaIjkingOver, naarWissels,
        vraag = if (recht.verleend) null else ({ Microfoonvraag(recht, "De app hoort per snaar of hij goed klinkt.") }),
    )
}

@Composable
fun AkkoordcheckInhoud(
    stand: Checkstand,
    ijking: IjkFase? = null,
    fout: Boolean = false,
    terug: () -> Unit = {},
    bijKeuze: (Akkoord) -> Unit = {},
    bijSnaren: () -> Unit = {},
    bijAanslag: () -> Unit = {},
    bijIjkingOver: () -> Unit = {},
    naarWissels: (Akkoord) -> Unit = {},
    vraag: (@Composable () -> Unit)? = null,
) {
    Column(Modifier.fillMaxSize()) {
        Houtkop("Akkoordcheck", terug = terug)
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
            vraag?.invoke()
            Column(Modifier.padding(Zijmarge), verticalArrangement = Arrangement.spacedBy(16.dp)) {
                Keuzerij(Akkoorden.alle, stand.akkoord, { it.naam }, bijKeuze = bijKeuze)
                if (ijking != null) Ijkkaart(ijking, bijOverslaan = bijIjkingOver)
                if (fout) Kaart(nadruk = true) { Text("De microfoon doet het niet. Misschien gebruikt een andere app hem.") }
                Row(horizontalArrangement = Arrangement.spacedBy(18.dp)) {
                    Akkoorddiagram(stand.akkoord, Modifier.width(150.dp), gemarkeerd = stand.huidigeSnaar, naamGroot = true)
                    Uitslagen(stand, Modifier.weight(1f))
                }
                if (ijking == null) Vervolg(stand, vraag == null, bijSnaren, bijAanslag, naarWissels)
            }
        }
    }
}

@Composable
private fun Uitslagen(stand: Checkstand, modifier: Modifier) {
    val opAanslag = stand.stap == Checkstap.AANSLAG || stand.stap == Checkstap.AANSLAG_GEDAAN
    val uitslag = if (opAanslag) stand.aanslag else stand.snaren
    Column(modifier.semantics { liveRegion = LiveRegionMode.Polite }) {
        for (snaar in 6 downTo 1) {
            val fret = stand.akkoord.fret(snaar)
            val oordeel = uitslag[snaar]
            val nu = snaar == stand.huidigeSnaar
            Row(Modifier.fillMaxWidth().heightIn(min = 34.dp), verticalAlignment = Alignment.CenterVertically) {
                Text("$snaar", Modifier.widthIn(min = 26.dp), style = MaterialTheme.typography.titleMedium)
                Text(
                    when {
                        fret == null -> "overslaan"
                        oordeel != null -> naam(oordeel)
                        nu -> "sla nu aan"
                        else -> "–"
                    },
                    color = when {
                        oordeel?.klinkt == Klinkt.DOF || oordeel?.klinkt == Klinkt.ANDERE_NOOT -> MaterialTheme.colorScheme.error
                        oordeel?.klinkt == Klinkt.GOED || nu -> MaterialTheme.colorScheme.primary
                        else -> MaterialTheme.colorScheme.onSurfaceVariant
                    },
                    fontWeight = if (oordeel != null || nu) FontWeight.SemiBold else null,
                    style = MaterialTheme.typography.bodyLarge,
                )
            }
        }
    }
}

private fun naam(oordeel: Klankoordeel): String = when (oordeel.klinkt) {
    Klinkt.GOED -> "goed"
    Klinkt.DOF -> "dof"
    Klinkt.ANDERE_NOOT -> oordeel.gehoord?.let { "klinkt als $it" } ?: "andere noot"
    Klinkt.ONZEKER -> "niet zeker"
}

@Composable
private fun Vervolg(stand: Checkstand, magLuisteren: Boolean, bijSnaren: () -> Unit, bijAanslag: () -> Unit, naarWissels: (Akkoord) -> Unit) {
    when (stand.stap) {
        Checkstap.KLAAR_OM_TE_BEGINNEN -> {
            Text("Pak ${stand.akkoord.naam} en sla de snaren één voor één aan, van dik naar dun. Laat elke snaar even klinken.", style = MaterialTheme.typography.bodyLarge)
            Hoofdknop("Begin", actief = magLuisteren, bijTik = bijSnaren)
        }
        Checkstap.SNAREN -> Text(
            stand.huidigeSnaar?.let { "Sla snaar $it aan." } ?: "", style = MaterialTheme.typography.headlineSmall,
        )
        Checkstap.SNAREN_GEDAAN -> {
            val mis = stand.snaren.filterValues { it.klinkt == Klinkt.DOF || it.klinkt == Klinkt.ANDERE_NOOT }.keys
            Text(
                when {
                    mis.isEmpty() && stand.snaren.values.all { it.klinkt == Klinkt.GOED } ->
                        "Alle snaren klinken. Sla het akkoord nu één keer in zijn geheel aan."
                    mis.isEmpty() -> "Geen snaar klinkt duidelijk fout. Sla het akkoord nu één keer in zijn geheel aan."
                    mis.size == 1 -> "Snaar ${mis.first()} is het zwakke punt. Kijk of een vinger hem raakt of te licht drukt."
                    else -> "Kijk naar snaar ${mis.sortedDescending().joinToString(" en ")}. Zet je vingers dichter bij de fret en probeer het opnieuw."
                },
                style = MaterialTheme.typography.bodyLarge,
            )
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                if (mis.isEmpty()) Hoofdknop("Eén aanslag", actief = magLuisteren, bijTik = bijAanslag)
                Nevenknop("Opnieuw", actief = magLuisteren, bijTik = bijSnaren)
            }
        }
        Checkstap.AANSLAG -> Text("Sla ${stand.akkoord.naam} één keer aan.", style = MaterialTheme.typography.headlineSmall)
        Checkstap.AANSLAG_GEDAAN -> {
            Text(
                "Dit is een snelle controle. Bij alle snaren tegelijk zijn de dunne vaak niet los te horen: dan staat er niet zeker.",
                style = MaterialTheme.typography.bodyMedium,
            )
            Hoofdknop("Wissels oefenen met ${stand.akkoord.naam}") { naarWissels(stand.akkoord) }
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Nevenknop("Nog een aanslag", actief = magLuisteren, bijTik = bijAanslag)
                Nevenknop("Opnieuw", actief = magLuisteren, bijTik = bijSnaren)
            }
        }
    }
}
