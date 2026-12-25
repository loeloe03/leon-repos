package nl.gitaarapp.ui.schermen

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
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
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import nl.gitaarapp.Onderdelen
import nl.gitaarapp.audio.Uitgang
import nl.gitaarapp.audio.Weergave
import nl.gitaarapp.kern.geluid.SAMPLERATE
import nl.gitaarapp.kern.luisteren.Vertraging
import nl.gitaarapp.kern.maat.Tikreeks
import nl.gitaarapp.kern.regels.Voorkeuren
import nl.gitaarapp.ui.onderdelen.Hoofdknop
import nl.gitaarapp.ui.onderdelen.Houtkop
import nl.gitaarapp.ui.onderdelen.Kaart
import nl.gitaarapp.ui.onderdelen.Microfoonvraag
import nl.gitaarapp.ui.onderdelen.Stapper
import nl.gitaarapp.ui.onderdelen.Zijmarge
import nl.gitaarapp.ui.onderdelen.rememberMicrofoonrecht
import kotlin.math.roundToInt

sealed interface Ijkstand {
    data object Klaar : Ijkstand
    data object Bezig : Ijkstand
    data class Gelukt(val ms: Double) : Ijkstand
    data class Mislukt(val reden: String) : Ijkstand
}

/** Meet hoeveel later de microfoon iets hoort dan de app het speelt, per audio-uitgang. */
class IjkModel(private val onderdelen: Onderdelen) : ViewModel() {
    private val _stand = MutableStateFlow<Ijkstand>(Ijkstand.Klaar)
    val stand: StateFlow<Ijkstand> = _stand.asStateFlow()
    val uitgang = onderdelen.uitgang
    val voorkeuren = onderdelen.bewaarplaats.voorkeuren
    val magLuisteren = onderdelen.microfoonMag
    val motor = onderdelen.motor.stand
    private var weergave: Weergave? = null
    private var beurt: Job? = null

    fun begin() {
        breekAf()
        onderdelen.motor.stop()
        _stand.value = Ijkstand.Bezig
        val naar = uitgang.value
        val reeks = Tikreeks(if (naar.koptelefoon) TIKKEN_MEETIKKEN else TIKKEN, AFSTAND, onderdelen.motor.voorraad)
        val opname = FloatArray((reeks.frame(reeks.aantal) + 3 * SAMPLERATE).toInt())
        onderdelen.luisterpost.neemOp(bijFout = { mislukt("De microfoon doet het niet.") }) { samples, aantal, begin ->
            val plek = begin.toInt()
            if (plek < opname.size) samples.copyInto(opname, plek, 0, minOf(aantal, opname.size - plek))
        }
        val microfoonklok = onderdelen.luisterpost.klok
        beurt = viewModelScope.launch {
            // Even wachten tot de opname echt loopt; de tijd zelf komt uit de tijdstempels.
            delay(400)
            val nu = onderdelen.speler.speel(reeks) { onderbroken ->
                weergave = null
                if (onderbroken) mislukt("Het geluid werd onderbroken.")
            }
            weergave = nu
            if (nu == null) return@launch mislukt("Er kan nu geen geluid klinken.")
            delay(reeks.frame(reeks.aantal) * 1000 / SAMPLERATE + 900)
            onderdelen.luisterpost.stop()
            nu.stop()
            weergave = null
            if (!nu.klok.bekend || !microfoonklok.bekend) return@launch mislukt("Android gaf geen tijden door. Probeer het opnieuw.")
            val gespeeld = (0 until reeks.aantal).map { microfoonklok.frame(nu.klok.tijdNs(reeks.frame(it))) }
            val uitslag = withContext(Dispatchers.Default) {
                if (naar.koptelefoon) {
                    // De eerste tikken zijn om erin te komen.
                    Vertraging.uitMeetikken(Vertraging.aanslagenIn(opname, SAMPLERATE), gespeeld.drop(2), SAMPLERATE)
                } else {
                    Vertraging.uitTikken(opname, gespeeld, SAMPLERATE)
                }
            }
            if (uitslag.betrouwbaar) {
                bewaar(naar, uitslag.ms)
                _stand.value = Ijkstand.Gelukt(uitslag.ms)
            } else {
                mislukt(
                    if (naar.koptelefoon) "Je tikken liepen te ver uiteen of waren niet te horen. Tik kort en gelijk met wat je hoort."
                    else "De microfoon hoorde de tikken niet goed. Zet het geluid harder en houd de kamer stil.",
                )
            }
        }
    }

    fun stelBij(stap: Int) {
        val naar = uitgang.value
        val nu = voorkeuren.value?.vertragingMs?.get(naar.sleutel) ?: 0.0
        bewaar(naar, nu + 5 * stap)
    }

    private fun bewaar(naar: Uitgang, ms: Double) {
        viewModelScope.launch { onderdelen.bewaarplaats.wijzig { it.copy(vertragingMs = it.vertragingMs + (naar.sleutel to ms)) } }
    }

    private fun mislukt(reden: String) {
        breekAf()
        _stand.value = Ijkstand.Mislukt(reden)
    }

    fun breekAf() {
        if (_stand.value != Ijkstand.Bezig) return
        beurt?.cancel()
        beurt = null
        weergave?.stop()
        weergave = null
        onderdelen.luisterpost.stop()
        _stand.value = Ijkstand.Klaar
    }

    private companion object {
        const val TIKKEN = 8
        const val TIKKEN_MEETIKKEN = 14
        const val AFSTAND = SAMPLERATE * 3 / 4
    }
}

@Composable
fun IjkScherm(model: IjkModel, terug: () -> Unit) {
    val stand by model.stand.collectAsStateWithLifecycle()
    val uitgang by model.uitgang.collectAsStateWithLifecycle()
    val voorkeuren by model.voorkeuren.collectAsStateWithLifecycle()
    val recht = rememberMicrofoonrecht(model.magLuisteren)
    val motor by model.motor.collectAsStateWithLifecycle()
    // Tikken van de metronoom zouden de meting bederven.
    LaunchedEffect(motor.bezig) { if (motor.bezig) model.breekAf() }
    LifecycleResumeEffect(Unit) { onPauseOrDispose { model.breekAf() } }
    IjkInhoud(
        stand, uitgang, (voorkeuren ?: Voorkeuren()).vertragingMs[uitgang.sleutel], terug, model::begin, model::stelBij,
        vraag = if (recht.verleend) null else ({ Microfoonvraag(recht, "De app vergelijkt wanneer hij een tik speelt en wanneer de microfoon hem hoort.") }),
    )
}

@Composable
fun IjkInhoud(
    stand: Ijkstand,
    uitgang: Uitgang,
    bewaardMs: Double?,
    terug: () -> Unit = {},
    bijBegin: () -> Unit = {},
    bijStel: (Int) -> Unit = {},
    vraag: (@Composable () -> Unit)? = null,
) {
    Column(Modifier.fillMaxSize()) {
        Houtkop("Vertraging ijken", terug = terug)
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
            vraag?.invoke()
            Column(Modifier.padding(Zijmarge), verticalArrangement = Arrangement.spacedBy(16.dp)) {
                Text(uitgang.naam, style = MaterialTheme.typography.headlineSmall)
                Text(
                    if (uitgang.koptelefoon) {
                        "Je hoort 14 tikken. Tik mee door één gedempte snaar te plukken, gelijk met de tik. De eerste twee zijn om erin te komen."
                    } else {
                        "Zet het geluid op een normaal volume en leg de telefoon neer zoals bij het oefenen. De app speelt acht tikken en hoort ze zelf terug. Speel zelf niets."
                    },
                    style = MaterialTheme.typography.bodyLarge,
                )
                if (uitgang.bluetooth) Kaart(nadruk = true) {
                    Text("Bluetooth is hiervoor minder geschikt: de vertraging is groot en verandert soms. Een bedrade of USB-C-koptelefoon werkt beter.")
                }
                when (stand) {
                    Ijkstand.Bezig -> {
                        Text(if (uitgang.koptelefoon) "Tik mee" else "Even luisteren", style = MaterialTheme.typography.headlineMedium)
                        LinearProgressIndicator(Modifier.fillMaxWidth())
                    }
                    is Ijkstand.Gelukt -> Kaart(Modifier.semantics { liveRegion = LiveRegionMode.Polite }, nadruk = true) {
                        Text("Gelukt: ${stand.ms.roundToInt()} ms", style = MaterialTheme.typography.headlineSmall)
                        Text("Bewaard. Met een andere luidspreker of koptelefoon ijk je apart.")
                    }
                    is Ijkstand.Mislukt -> Kaart(Modifier.semantics { liveRegion = LiveRegionMode.Polite }, nadruk = true) {
                        Text("Niet gelukt", style = MaterialTheme.typography.headlineSmall)
                        Text(stand.reden)
                    }
                    Ijkstand.Klaar -> Unit
                }
                if (stand != Ijkstand.Bezig) {
                    Hoofdknop(if (bewaardMs == null) "Begin" else "Opnieuw ijken", actief = vraag == null, bijTik = bijBegin)
                    if (bewaardMs != null) {
                        Text("Zo staat het nu ingesteld. Lijkt alles steeds een vast stukje te laat, zet het getal dan hoger.")
                        Stapper("${bewaardMs.roundToInt()} ms", "Vertraging", bijStap = bijStel)
                    }
                }
            }
        }
    }
}
