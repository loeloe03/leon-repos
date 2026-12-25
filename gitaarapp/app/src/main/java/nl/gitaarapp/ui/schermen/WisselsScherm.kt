package nl.gitaarapp.ui.schermen

import android.os.SystemClock
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.State
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import nl.gitaarapp.Onderdelen
import nl.gitaarapp.audio.Motorfase
import nl.gitaarapp.audio.Speelpositie
import nl.gitaarapp.kern.geluid.SAMPLERATE
import nl.gitaarapp.kern.inhoud.Akkoord
import nl.gitaarapp.kern.inhoud.Akkoorden
import nl.gitaarapp.kern.luisteren.IjkFase
import nl.gitaarapp.kern.luisteren.Wisselteller
import nl.gitaarapp.ui.klok
import nl.gitaarapp.ui.onderdelen.Akkoorddiagram
import nl.gitaarapp.ui.onderdelen.Hoofdknop
import nl.gitaarapp.ui.onderdelen.Houtkop
import nl.gitaarapp.ui.onderdelen.Ijkkaart
import nl.gitaarapp.ui.onderdelen.Kaart
import nl.gitaarapp.ui.onderdelen.Kiezer
import nl.gitaarapp.ui.onderdelen.Nevenknop
import nl.gitaarapp.ui.onderdelen.Zijmarge
import nl.gitaarapp.ui.onderdelen.rememberMicrofoonrecht

data class Wisselstand(
    val a: Akkoord,
    val b: Akkoord,
    val telt: Boolean = false,
    val schoon: Int = 0,
    val resterendMs: Long = MINUUT_MS,
    /** Uitslag van de laatste volle minuut. */
    val uitslag: Int? = null,
    val fout: Boolean = false,
) {
    companion object {
        const val MINUUT_MS = 60_000L
    }
}

class WisselsModel(private val onderdelen: Onderdelen, a: Akkoord, b: Akkoord) : ViewModel() {
    private val _stand = MutableStateFlow(Wisselstand(a, b))
    val stand: StateFlow<Wisselstand> = _stand.asStateFlow()
    val motor = onderdelen.motor
    val ijking = onderdelen.luisterpost.ijking
    val magLuisteren = onderdelen.microfoonMag
    private var minuut: Job? = null

    fun kies(a: Akkoord, b: Akkoord) {
        stop()
        motor.stop()
        _stand.value = Wisselstand(a, b)
    }

    fun metronoom() {
        if (motor.stand.value.bezig) motor.stop() else _stand.value.let { onderdelen.regie.startWissels(it.a, it.b) }
    }

    fun begin() {
        // Een patroon dat nog meeluistert zou de microfoon willen delen.
        if (motor.stand.value.opdracht?.luisterwijze != null) motor.stop()
        val (a, b) = _stand.value
        _stand.update { Wisselstand(a, b, telt = true) }
        onderdelen.luisterpost.luister(bijFout = {
            stop()
            _stand.update { it.copy(fout = true) }
        }) { ruisvloer ->
            val teller = Wisselteller(a, b, SAMPLERATE, ruisvloer)
            loopMinuut();
            { samples, aantal, _ ->
                teller.voegToe(samples, aantal)
                _stand.update { if (it.telt && it.schoon != teller.schoon) it.copy(schoon = teller.schoon) else it }
            }
        }
    }

    private fun loopMinuut() {
        val einde = SystemClock.elapsedRealtime() + Wisselstand.MINUUT_MS
        minuut = viewModelScope.launch {
            while (true) {
                val rest = einde - SystemClock.elapsedRealtime()
                if (rest <= 0) break
                _stand.update { it.copy(resterendMs = rest) }
                delay(200)
            }
            onderdelen.luisterpost.stop()
            _stand.update { it.copy(telt = false, uitslag = it.schoon) }
        }
    }

    fun slaIjkingOver() = onderdelen.luisterpost.slaIjkingOver()

    fun stop() {
        if (!_stand.value.telt) return
        minuut?.cancel()
        onderdelen.luisterpost.stop()
        _stand.update { it.copy(telt = false) }
    }
}

@Composable
fun WisselsScherm(model: WisselsModel, terug: () -> Unit) {
    val stand by model.stand.collectAsStateWithLifecycle()
    val motor by model.motor.stand.collectAsStateWithLifecycle()
    val ijking by model.ijking.collectAsStateWithLifecycle()
    val recht = rememberMicrofoonrecht(model.magLuisteren)
    val hier = motor.opdracht?.akkoorden == listOf(stand.a, stand.b)
    val positie = rememberPositie(model.motor, motor.fase == Motorfase.SPEELT && hier)
    LifecycleResumeEffect(Unit) { onPauseOrDispose { model.stop() } }
    WisselsInhoud(
        stand, hier && motor.bezig, positie, ijking.takeIf { stand.telt }, terug, model::kies, model::metronoom,
        bijBegin = { recht.metMicrofoon(model::begin) }, bijStop = model::stop, bijIjkingOver = model::slaIjkingOver,
    )
}

@Composable
fun WisselsInhoud(
    stand: Wisselstand,
    metronoom: Boolean,
    positie: State<Speelpositie?>,
    ijking: IjkFase? = null,
    terug: () -> Unit = {},
    bijKeuze: (Akkoord, Akkoord) -> Unit = { _, _ -> },
    bijMetronoom: () -> Unit = {},
    bijBegin: () -> Unit = {},
    bijStop: () -> Unit = {},
    bijIjkingOver: () -> Unit = {},
) {
    val nu by remember { derivedStateOf { positie.value?.let { maxOf(it.maat, 0) % 2 } } }
    val aftellen by remember { derivedStateOf { positie.value?.aftellen == true } }
    val tel by remember { derivedStateOf { positie.value?.let { it.stap / 2 + 1 } } }
    Column(Modifier.fillMaxSize()) {
        Houtkop("Akkoordwissels", terug = terug)
        Column(
            Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(Zijmarge),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Akkoorddiagram(stand.a, Modifier.weight(1f), actief = nu == 0, naamGroot = true)
                Akkoorddiagram(stand.b, Modifier.weight(1f), actief = nu == 1, naamGroot = true)
            }
            if (ijking != null) Ijkkaart(ijking, bijOverslaan = bijIjkingOver)
            if (stand.fout) Kaart(nadruk = true) { Text("De microfoon doet het niet. Misschien gebruikt een andere app hem.") }
            if (stand.telt && ijking == null) {
                Kaart(Modifier.semantics { liveRegion = LiveRegionMode.Polite }, nadruk = true) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("${stand.schoon}", style = MaterialTheme.typography.displayLarge)
                        Text("  schone wissels", Modifier.weight(1f), style = MaterialTheme.typography.titleMedium)
                        Text(klok(stand.resterendMs), style = MaterialTheme.typography.headlineMedium)
                    }
                    Text("Wissel zo vaak je kunt en sla elk akkoord één keer rustig aan.")
                    Nevenknop("Stop met tellen", bijTik = bijStop)
                }
            } else if (metronoom) {
                Text(
                    when {
                        tel == null -> " "
                        aftellen -> "Aftellen: $tel"
                        else -> "Tel $tel"
                    },
                    style = MaterialTheme.typography.displaySmall,
                )
            }
            stand.uitslag?.let { aantal ->
                Kaart(nadruk = true) {
                    Text("$aantal schone wissels in een minuut", style = MaterialTheme.typography.headlineSmall)
                    Text("Een wissel telt als het andere akkoord helder klonk.")
                }
            }
            if (!stand.telt) {
                Text("Elke maat het andere akkoord. Laat je vingers tegelijk landen; hard hoeft niet.", style = MaterialTheme.typography.bodyLarge)
                Nevenknop(if (metronoom) "Stop de metronoom" else "Wissel op de metronoom", Modifier.fillMaxWidth(), bijTik = bijMetronoom)
                Hoofdknop("Tel een minuut mijn wissels", Modifier.fillMaxWidth(), bijTik = bijBegin)
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    Kiezer("Van", Akkoorden.alle - stand.b, stand.a, { it.naam }, Modifier.weight(1f)) { bijKeuze(it, stand.b) }
                    Kiezer("Naar", Akkoorden.alle - stand.a, stand.b, { it.naam }, Modifier.weight(1f)) { bijKeuze(stand.a, it) }
                }
            }
        }
    }
}
