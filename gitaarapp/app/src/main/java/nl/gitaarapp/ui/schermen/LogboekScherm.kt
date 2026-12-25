package nl.gitaarapp.ui.schermen

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.SnackbarDuration
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.SnackbarResult
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import kotlinx.coroutines.launch
import nl.gitaarapp.Onderdelen
import nl.gitaarapp.kern.inhoud.Patronen
import nl.gitaarapp.kern.inhoud.Stap
import nl.gitaarapp.kern.regels.Logboek
import nl.gitaarapp.kern.regels.Sessie
import nl.gitaarapp.ui.onderdelen.Deel
import nl.gitaarapp.ui.onderdelen.Houtkop
import nl.gitaarapp.ui.onderdelen.Iconen
import nl.gitaarapp.ui.onderdelen.Kiezer
import nl.gitaarapp.ui.onderdelen.Lijngrafiek
import nl.gitaarapp.ui.onderdelen.Punt
import nl.gitaarapp.ui.onderdelen.Staafgrafiek
import nl.gitaarapp.ui.onderdelen.Zijmarge
import nl.gitaarapp.ui.onderdelen.strepen
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import kotlin.math.abs
import kotlin.math.roundToInt

@Composable
fun LogboekScherm(onderdelen: Onderdelen, menu: @Composable RowScope.() -> Unit) {
    val sessies by onderdelen.bewaarplaats.sessies.collectAsStateWithLifecycle()
    val melder = remember { SnackbarHostState() }
    val scope = rememberCoroutineScope()
    Box {
        LogboekInhoud(sessies ?: return, LocalDate.now(), menu = menu) { sessie ->
            // Verwijderen maakt altijd af, ook als je meteen weggaat. Terugzetten kan zolang de melding staat.
            onderdelen.scope.launch { onderdelen.bewaarplaats.verwijder(sessie) }
            scope.launch {
                melder.currentSnackbarData?.dismiss()
                val uit = melder.showSnackbar("Sessie verwijderd", "Ongedaan maken", duration = SnackbarDuration.Long)
                if (uit == SnackbarResult.ActionPerformed) onderdelen.scope.launch { onderdelen.bewaarplaats.bewaar(sessie) }
            }
        }
        SnackbarHost(melder, Modifier.align(Alignment.BottomCenter))
    }
}

@Composable
fun LogboekInhoud(
    sessies: List<Sessie>,
    vandaag: LocalDate,
    zone: ZoneId = ZoneId.systemDefault(),
    menu: @Composable RowScope.() -> Unit = {},
    bijWeg: (Sessie) -> Unit = {},
) {
    Column(Modifier.fillMaxSize()) {
        Houtkop("Logboek", actie = menu)
        if (sessies.isEmpty()) {
            Text(
                "Hier komen je sessies. Oefen een blok bij Vandaag en sla het op.",
                Modifier.padding(Zijmarge), style = MaterialTheme.typography.bodyLarge,
            )
            return
        }
        LazyColumn(Modifier.fillMaxSize()) {
            item("minuten") { Minuten(sessies, vandaag, zone, Modifier.padding(Zijmarge)) }
            item("patroon") { Patroonverloop(sessies, zone, Modifier.padding(horizontal = Zijmarge).padding(top = 8.dp, bottom = 20.dp)) }
            item("kop") {
                Text(
                    if (sessies.size == 1) "1 sessie" else "${sessies.size} sessies",
                    Modifier.padding(horizontal = Zijmarge, vertical = 8.dp).semantics { heading() }, style = MaterialTheme.typography.titleLarge,
                )
            }
            items(sessies, key = { it.id }) { sessie ->
                HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                Sessierij(sessie, zone) { bijWeg(sessie) }
            }
        }
    }
}

@Composable
private fun Minuten(sessies: List<Sessie>, vandaag: LocalDate, zone: ZoneId, modifier: Modifier) {
    val dagen = remember(sessies, vandaag, zone) { Logboek.minutenPerDag(sessies, vandaag, zone) }
    var gekozen by remember(dagen) { mutableIntStateOf(dagen.lastIndex) }
    val totaal = dagen.sumOf { it.second }
    Deel("Laatste 14 dagen", modifier) {
        val (dag, aantal) = dagen[gekozen]
        Text(
            "${if (dag == vandaag) "Vandaag" else dag.format(DAG).replaceFirstChar(Char::uppercase)}: ${minuten(aantal)}. Samen ${minuten(totaal)}.",
            style = MaterialTheme.typography.bodyLarge,
        )
        Staafgrafiek(
            dagen.map { it.second }, dagen.map { "${it.first.dayOfMonth}" }, gekozen, strepen(maxOf(20.0, dagen.maxOf { it.second }.toDouble()), 10),
            beschrijving = "Minuten per dag. " + dagen.filter { it.second > 0 }.joinToString { "${it.first.format(DAG)} ${it.second}" },
        ) { gekozen = it }
    }
}

@Composable
private fun Patroonverloop(sessies: List<Sessie>, zone: ZoneId, modifier: Modifier) {
    // Oudste eerst. Alleen sessies waarin geluisterd is hebben iets te tekenen.
    val beluisterd = remember(sessies) { sessies.filter { it.percentageGoed != null }.sortedBy { it.tijdMs } }
    val patronen = beluisterd.map { it.patroon }.distinct().sorted()
    var keuze by rememberSaveable { mutableStateOf<Int?>(null) }
    val patroon = keuze?.takeIf { it in patronen } ?: beluisterd.lastOrNull()?.patroon
    Deel("Per patroon", modifier) {
        if (patroon == null) {
            Text("Zet luisteren aan bij Patronen. Dan zie je hier hoe nauwkeurig je speelt.")
            return@Deel
        }
        Kiezer("Patroon", patronen, patroon, { "$it. ${Patronen.van(it).naam}" }) { keuze = it }
        val rij = beluisterd.filter { it.patroon == patroon }
        var gekozen by remember(rij) { mutableIntStateOf(rij.lastIndex) }
        val sessie = rij[gekozen]
        Text(
            "${moment(sessie, zone).format(DAG).replaceFirstChar(Char::uppercase)} op ${sessie.bpm} bpm: ${uitslag(sessie)}.",
            style = MaterialTheme.typography.bodyLarge,
        )
        if (rij.size < 2) {
            Text("Vanaf twee sessies zie je hier een lijn.", color = MaterialTheme.colorScheme.onSurfaceVariant)
            return@Deel
        }
        Text("Goed gespeeld", style = MaterialTheme.typography.titleSmall)
        Lijngrafiek(
            rij.map { Punt(it.tijdMs, it.percentageGoed!!) }, gekozen, listOf(0, 50, 100), "%",
            "Goed gespeeld van ${rij.first().percentageGoed!!.roundToInt()} naar ${rij.last().percentageGoed!!.roundToInt()} procent in ${rij.size} sessies",
        ) { gekozen = it }
        if (rij.all { it.spreidingMs != null }) {
            Text("Gemiddeld naast de tel, lager is strakker", style = MaterialTheme.typography.titleSmall)
            Lijngrafiek(
                rij.map { Punt(it.tijdMs, it.spreidingMs!!) }, gekozen, strepen(maxOf(40.0, rij.maxOf { it.spreidingMs!! }), 20), " ms",
                "Gemiddeld naast de tel van ${rij.first().spreidingMs!!.roundToInt()} naar ${rij.last().spreidingMs!!.roundToInt()} milliseconden",
            ) { gekozen = it }
        }
    }
}

@Composable
private fun Sessierij(sessie: Sessie, zone: ZoneId, bijWeg: () -> Unit) {
    Row(Modifier.fillMaxWidth().padding(start = Zijmarge, end = 6.dp, top = 12.dp, bottom = 12.dp), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            val wanneer = moment(sessie, zone)
            Text(wanneer.format(DAG_EN_TIJD).replaceFirstChar(Char::uppercase), style = MaterialTheme.typography.titleMedium)
            Text("Week ${sessie.week}, ${Patronen.van(sessie.patroon).naam.lowercase()} op ${sessie.bpm} bpm")
            Text("${minuten(sessie.minuten)}, ${sessie.gevoel.naam.lowercase()}")
            if (sessie.percentageGoed != null) Text(uitslag(sessie).replaceFirstChar(Char::uppercase) + zwakste(sessie))
            if (sessie.notitie.isNotBlank()) Text("“${sessie.notitie}”", color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        IconButton(bijWeg) { Icon(Iconen.Weg, "Verwijder de sessie van ${moment(sessie, zone).format(DAG)}") }
    }
}

private fun moment(sessie: Sessie, zone: ZoneId) = Instant.ofEpochMilli(sessie.tijdMs).atZone(zone)

private fun uitslag(s: Sessie): String {
    val goed = "${s.percentageGoed!!.roundToInt()}% goed"
    val naast = s.spreidingMs?.let { ", ${it.roundToInt()} ms naast de tel" }.orEmpty()
    val kant = s.afwijkingMs?.takeIf { abs(it) >= 10 }?.let { if (it < 0) ", vaker te vroeg" else ", vaker te laat" }.orEmpty()
    return goed + naast + kant
}

private fun zwakste(s: Sessie): String {
    val delen = listOfNotNull(s.zwaksteStap?.let { "tel ${Stap.telnaam(it)}" }, s.zwaksteAkkoord)
    return if (delen.isEmpty()) "" else ". Lastigst: ${delen.joinToString(" en ")}"
}

private val DAG = DateTimeFormatter.ofPattern("EEEE d MMM", Nederlands)
private val DAG_EN_TIJD = DateTimeFormatter.ofPattern("EEEE d MMM, HH:mm", Nederlands)
