package nl.gitaarapp.ui.schermen

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale
import kotlin.math.roundToInt
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch
import nl.gitaarapp.Onderdelen
import nl.gitaarapp.kern.inhoud.Week
import nl.gitaarapp.kern.inhoud.Weken
import nl.gitaarapp.kern.regels.Bloksoort
import nl.gitaarapp.kern.regels.Gevoel
import nl.gitaarapp.kern.regels.Voorkeuren
import nl.gitaarapp.kern.regels.WISSEL_BPM
import nl.gitaarapp.kern.regels.Weekregels
import nl.gitaarapp.oefenen.Dagstand
import nl.gitaarapp.oefenen.Opgeslagen
import nl.gitaarapp.ui.onderdelen.Deel
import nl.gitaarapp.ui.onderdelen.Hoofdknop
import nl.gitaarapp.ui.onderdelen.Houtkop
import nl.gitaarapp.ui.onderdelen.Iconen
import nl.gitaarapp.ui.onderdelen.Kaart
import nl.gitaarapp.ui.onderdelen.Keuzerij
import nl.gitaarapp.ui.onderdelen.Nevenknop
import nl.gitaarapp.ui.onderdelen.Tekstknop
import nl.gitaarapp.ui.onderdelen.Zijmarge
import nl.gitaarapp.ui.thema.Hout

val Nederlands: Locale = Locale.forLanguageTag("nl-NL")

data class Vandaagstand(
    val week: Week = Weken.van(1),
    val bpm: Int = week.startBpm,
    val sessiesInWeek: Int = 0,
    val voorstel: Week? = null,
    val dag: Dagstand = Dagstand(),
    val opgeslagen: Opgeslagen? = null,
)

class VandaagModel(private val onderdelen: Onderdelen) : ViewModel() {
    private val opgeslagen = MutableStateFlow<Opgeslagen?>(null)
    private val blijf = MutableStateFlow<Int?>(null)

    private val bewaarplaats = onderdelen.bewaarplaats

    val stand = combine(bewaarplaats.voorkeuren, bewaarplaats.sessies, onderdelen.sessiebeheer.stand, opgeslagen, blijf) { v, sessies, dag, op, blijf ->
        val voorkeuren = v ?: Voorkeuren()
        val week = if (dag.begonnenOpMs != null) dag.week else Weken.van(voorkeuren.week)
        val aantal = sessies.orEmpty().count { it.week == week.nr }
        val voorstel = Weekregels.voorstel(week, voorkeuren.tempo(week), aantal, Weken.alle.size)
        Vandaagstand(
            week, voorkeuren.tempo(week), aantal,
            voorstel?.takeIf { it != blijf && dag.begonnenOpMs == null }?.let(Weken::van),
            dag, op,
        )
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), Vandaagstand())

    fun bewaar(gevoel: Gevoel, notitie: String) {
        // Niet in viewModelScope: opslaan moet afmaken, ook als je meteen een ander scherm opent.
        onderdelen.scope.launch { opgeslagen.value = onderdelen.sessiebeheer.bewaar(gevoel, notitie) }
    }

    fun gooiWeg() = onderdelen.sessiebeheer.gooiWeg()

    fun naarWeek(week: Week) {
        opgeslagen.value = null
        onderdelen.kiesWeek(week)
    }

    fun blijfInWeek() {
        blijf.value = stand.value.voorstel?.nr
    }

    fun begonnen() {
        opgeslagen.value = null
    }
}

@Composable
fun VandaagScherm(model: VandaagModel, menu: @Composable RowScope.() -> Unit, naarStemmen: () -> Unit, bijBegin: (Bloksoort) -> Unit) {
    val stand by model.stand.collectAsStateWithLifecycle()
    VandaagInhoud(
        stand, LocalDate.now(), menu, naarStemmen,
        bijBegin = {
            model.begonnen()
            bijBegin(it)
        },
        bijBewaar = model::bewaar, bijGooiWeg = model::gooiWeg, bijNieuweWeek = model::naarWeek, bijBlijf = model::blijfInWeek,
    )
}

@Composable
fun VandaagInhoud(
    stand: Vandaagstand,
    vandaag: LocalDate,
    menu: @Composable RowScope.() -> Unit = {},
    naarStemmen: () -> Unit = {},
    bijBegin: (Bloksoort) -> Unit = {},
    bijBewaar: (Gevoel, String) -> Unit = { _, _ -> },
    bijGooiWeg: () -> Unit = {},
    bijNieuweWeek: (Week) -> Unit = {},
    bijBlijf: () -> Unit = {},
) {
    val week = stand.week
    val dag = stand.dag
    val volgende = dag.sessie.volgende
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
        Houtkop(week.titel, actie = menu) {
            Text("Week ${week.nr} van ${Weken.alle.size}", Modifier.padding(horizontal = Zijmarge), color = Hout.Omwonden, style = MaterialTheme.typography.titleMedium)
            Tempovoortgang(week, stand.bpm)
        }
        Column(Modifier.padding(Zijmarge), verticalArrangement = Arrangement.spacedBy(20.dp)) {
            stand.opgeslagen?.let { Opgeslagenkaart(it) }
            stand.voorstel?.let { nieuw ->
                Kaart(nadruk = true) {
                    Text("Klaar voor week ${nieuw.nr}?", style = MaterialTheme.typography.headlineSmall)
                    Text("Je speelt op het doeltempo en hebt ${stand.sessiesInWeek} sessies gedaan. Hierna komt: ${nieuw.titel}.")
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                        Hoofdknop("Naar week ${nieuw.nr}") { bijNieuweWeek(nieuw) }
                        Tekstknop("Nog even blijven", bijTik = bijBlijf)
                    }
                }
            }
            Text(week.waarom, style = MaterialTheme.typography.bodyLarge)
            val begonnen = dag.begonnenOpMs?.let { Instant.ofEpochMilli(it).atZone(ZoneId.systemDefault()).toLocalDate() }
            if (begonnen != null && begonnen != vandaag) {
                Kaart(nadruk = true) {
                    val naam = begonnen.format(DateTimeFormatter.ofPattern("EEEE d MMMM", Nederlands))
                    Text("Je sessie van $naam staat nog open. Sla hem hieronder op of gooi hem weg voordat je opnieuw begint.")
                }
            }
            if (dag.sessie.actief == null && volgende != null) {
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    Hoofdknop(if (dag.sessie.klaar.isEmpty()) "Begin" else "Verder met ${volgende.titel.lowercase()}", Modifier.weight(1f)) { bijBegin(volgende) }
                    Nevenknop("Stemmen", bijTik = naarStemmen)
                }
            }
            Column {
                for (blok in Bloksoort.entries) {
                    if (blok.ordinal > 0) HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                    Blok(blok, uitleg(blok, week, stand.bpm), dag) { bijBegin(blok) }
                }
            }
            if (begonnen != null && dag.totaalMs > 0) Opslaankaart(dag, bijBewaar, bijGooiWeg)
        }
    }
}

private fun uitleg(blok: Bloksoort, week: Week, bpm: Int): String = when (blok) {
    Bloksoort.WISSELS -> "${week.wissel.first.naam} en ${week.wissel.second.naam}, elke maat wisselen op $WISSEL_BPM bpm."
    Bloksoort.PATROON -> "${week.patroon.naam} met ${week.schema.naam}, vanaf $bpm bpm."
    Bloksoort.DRIEKLANKEN -> week.drieklankTaak
    Bloksoort.MUZIEK -> week.muziekOpdracht
}

/** Een snaar van starttempo naar doeltempo, met de vinger op het tempo van nu. */
@Composable
private fun Tempovoortgang(week: Week, bpm: Int) {
    val deel = ((bpm - week.startBpm).toFloat() / (week.doelBpm - week.startBpm)).coerceIn(0f, 1f)
    Column(
        Modifier.fillMaxWidth().padding(horizontal = Zijmarge).padding(top = 10.dp, bottom = 18.dp)
            .clearAndSetSemantics { contentDescription = "Tempo nu $bpm, begin ${week.startBpm}, doel ${week.doelBpm} slagen per minuut" },
    ) {
        Row(verticalAlignment = Alignment.Bottom) {
            Text("$bpm", Modifier.alignByBaseline(), color = Hout.Vuren, style = MaterialTheme.typography.displayLarge)
            Text(" bpm", Modifier.alignByBaseline(), color = Hout.Omwonden, style = MaterialTheme.typography.titleLarge)
        }
        Canvas(Modifier.fillMaxWidth().height(28.dp)) {
            val straal = 9.dp.toPx()
            val y = size.height / 2
            val x = straal + deel * (size.width - 2 * straal)
            drawLine(Hout.Omwonden.copy(alpha = 0.45f), Offset(0f, y), Offset(size.width, y), 3.dp.toPx())
            drawLine(Hout.Turquoise, Offset(0f, y), Offset(x, y), 3.dp.toPx())
            for (kant in listOf(0f, size.width)) drawLine(Hout.Vuren, Offset(kant, y - 8.dp.toPx()), Offset(kant, y + 8.dp.toPx()), 3.dp.toPx(), StrokeCap.Round)
            drawCircle(Hout.Palissander, straal + 2.dp.toPx(), Offset(x, y))
            drawCircle(Hout.Turquoise, straal, Offset(x, y))
        }
        Row {
            Text("begin ${week.startBpm}", Modifier.weight(1f), color = Hout.Omwonden, style = MaterialTheme.typography.labelMedium)
            Text("doel ${week.doelBpm}", color = Hout.Omwonden, style = MaterialTheme.typography.labelMedium)
        }
    }
}

@Composable
private fun Blok(blok: Bloksoort, uitleg: String, dag: Dagstand, bijTik: () -> Unit) {
    val klaar = blok in dag.sessie.klaar
    val bezig = blok == dag.sessie.actief
    Surface(onClick = bijTik, enabled = !bezig, color = MaterialTheme.colorScheme.background) {
        Row(Modifier.fillMaxWidth().heightIn(min = 76.dp).padding(vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
            if (klaar) {
                Icon(Iconen.Vink, "Klaar", Modifier.padding(end = 12.dp).size(24.dp), tint = MaterialTheme.colorScheme.primary)
            } else {
                Text("${blok.ordinal + 1}", Modifier.width(36.dp), color = MaterialTheme.colorScheme.primary, style = MaterialTheme.typography.headlineMedium)
            }
            Column(Modifier.weight(1f)) {
                Text(blok.titel, style = MaterialTheme.typography.titleLarge)
                Text(uitleg, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            Text(
                if (bezig) (if (dag.sessie.loopt) "bezig" else "pauze") else "${blok.minuten} min",
                Modifier.padding(start = 12.dp), style = MaterialTheme.typography.titleMedium,
            )
        }
    }
}

@Composable
private fun Opslaankaart(dag: Dagstand, bijBewaar: (Gevoel, String) -> Unit, bijGooiWeg: () -> Unit) {
    var gevoel by rememberSaveable { mutableStateOf<Gevoel?>(null) }
    var notitie by rememberSaveable { mutableStateOf("") }
    var zeker by rememberSaveable { mutableStateOf(false) }
    Deel("Sessie opslaan") {
        val goed = dag.telling.rapport().percentageGoed?.let { " Het patroon ging voor ${it.roundToInt()}% goed." }.orEmpty()
        Text(minuten(dag.minuten).replaceFirstChar(Char::uppercase) + " geoefend." + goed)
        Text("Hoe ging het?")
        Keuzerij(Gevoel.entries, gevoel, { it!!.naam }) { gevoel = it }
        OutlinedTextField(
            notitie, { notitie = it.take(300) }, Modifier.fillMaxWidth(), label = { Text("Notitie, mag leeg blijven") },
        )
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
            Hoofdknop("Opslaan", actief = gevoel != null) { gevoel?.let { bijBewaar(it, notitie) } }
            TextButton({ if (zeker) bijGooiWeg() else zeker = true }, Modifier.heightIn(min = 48.dp)) {
                Text(if (zeker) "Tik nog eens om weg te gooien" else "Weggooien")
            }
        }
    }
}

@Composable
private fun Opgeslagenkaart(o: Opgeslagen) {
    Kaart(Modifier.semantics { liveRegion = LiveRegionMode.Polite }, nadruk = true) {
        Text("Opgeslagen", style = MaterialTheme.typography.headlineSmall)
        val goed = o.percentageGoed
        Text(
            when {
                o.nieuwBpm > o.oudBpm -> "Volgende keer begin je op ${o.nieuwBpm} bpm, ${o.nieuwBpm - o.oudBpm} sneller dan nu."
                o.nieuwBpm < o.oudBpm -> "Volgende keer begin je op ${o.nieuwBpm} bpm, ${o.oudBpm - o.nieuwBpm} rustiger dan nu."
                goed != null && goed < 70 -> "Het tempo blijft ${o.nieuwBpm} bpm, want ${goed.roundToInt()}% ging goed. Vanaf 70% gaat het omhoog."
                o.nieuwBpm >= o.week.doelBpm -> "Je zit op het doeltempo van deze week: ${o.nieuwBpm} bpm."
                else -> "Het tempo blijft ${o.nieuwBpm} bpm."
            },
        )
    }
}

fun minuten(aantal: Int): String = if (aantal == 1) "1 minuut" else "$aantal minuten"
