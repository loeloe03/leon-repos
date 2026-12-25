package nl.gitaarapp.ui.schermen

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.relocation.BringIntoViewRequester
import androidx.compose.foundation.relocation.bringIntoViewRequester
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import kotlinx.coroutines.delay
import nl.gitaarapp.Onderdelen
import nl.gitaarapp.kern.inhoud.Week
import nl.gitaarapp.kern.inhoud.Weken
import nl.gitaarapp.kern.regels.Voorkeuren
import nl.gitaarapp.ui.onderdelen.Hoofdknop
import nl.gitaarapp.ui.onderdelen.Houtkop
import nl.gitaarapp.ui.onderdelen.Zijmarge

@Composable
fun SchemaScherm(onderdelen: Onderdelen, menu: @Composable RowScope.() -> Unit, naarVandaag: () -> Unit) {
    val voorkeuren by onderdelen.bewaarplaats.voorkeuren.collectAsStateWithLifecycle()
    val dag by onderdelen.sessiebeheer.stand.collectAsStateWithLifecycle()
    SchemaInhoud(voorkeuren ?: return, openSessie = dag.begonnenOpMs?.let { dag.week }, menu = menu) {
        onderdelen.kiesWeek(it)
        naarVandaag()
    }
}

@Composable
fun SchemaInhoud(
    voorkeuren: Voorkeuren,
    /** Week van een sessie die nog niet is opgeslagen. */
    openSessie: Week? = null,
    beginOpen: Int? = null,
    menu: @Composable RowScope.() -> Unit = {},
    bijKies: (Week) -> Unit = {},
) {
    var open by rememberSaveable { mutableStateOf(beginOpen) }
    val lijst = rememberLazyListState(initialFirstVisibleItemIndex = (voorkeuren.week - 2).coerceAtLeast(0))
    Column(Modifier.fillMaxSize()) {
        Houtkop("Schema van 12 weken", actie = menu)
        LazyColumn(Modifier.fillMaxSize(), state = lijst) {
            items(Weken.alle, key = { it.nr }) { week ->
                val gekozen = week.nr == voorkeuren.week
                Weekrij(week, voorkeuren.tempo(week), gekozen, open == week.nr, openSessie, { open = if (open == week.nr) null else week.nr }) { bijKies(week) }
                HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
            }
        }
    }
}

@Composable
private fun Weekrij(week: Week, bpm: Int, gekozen: Boolean, open: Boolean, openSessie: Week?, bijTik: () -> Unit, bijKies: () -> Unit) {
    val kleuren = MaterialTheme.colorScheme
    Surface(color = if (gekozen) kleuren.primaryContainer else kleuren.background, contentColor = if (gekozen) kleuren.onPrimaryContainer else kleuren.onBackground) {
        Column {
            Row(
                Modifier.fillMaxWidth().clickable(onClick = bijTik).semantics { stateDescription = if (open) "uitgeklapt" else "ingeklapt" }
                    .heightIn(min = 84.dp).padding(horizontal = Zijmarge, vertical = 12.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text("${week.nr}", Modifier.width(44.dp), color = if (gekozen) kleuren.onPrimaryContainer else kleuren.primary, style = MaterialTheme.typography.headlineLarge)
                Column(Modifier.weight(1f)) {
                    Text(week.titel, style = MaterialTheme.typography.titleLarge)
                    Text("${week.patroon.naam} met ${week.schema.naam}")
                    if (gekozen) Text("Deze week", style = MaterialTheme.typography.labelLarge)
                }
                Column(Modifier.padding(start = 10.dp), horizontalAlignment = Alignment.End) {
                    Text("$bpm", style = MaterialTheme.typography.titleLarge)
                    Text("doel ${week.doelBpm}", style = MaterialTheme.typography.labelMedium)
                }
            }
            AnimatedVisibility(open) {
                // Een week onderaan klapt onder de balk open; schuif hem in beeld.
                val beeld = remember { BringIntoViewRequester() }
                LaunchedEffect(Unit) {
                    delay(300)
                    beeld.bringIntoView()
                }
                Column(Modifier.bringIntoViewRequester(beeld).padding(start = Zijmarge + 44.dp, end = Zijmarge, bottom = 18.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text(week.waarom)
                    Text("Begint op ${week.startBpm} bpm. Wissel tussen ${week.wissel.first.naam} en ${week.wissel.second.naam}.")
                    Text(week.drieklankTaak)
                    Text(week.muziekOpdracht)
                    if (!gekozen) {
                        if (openSessie != null && openSessie != week) Text("Je open sessie blijft bij week ${openSessie.nr} horen tot je hem opslaat.", style = MaterialTheme.typography.bodySmall)
                        Hoofdknop("Kies week ${week.nr}", bijTik = bijKies)
                    }
                }
            }
        }
    }
}
