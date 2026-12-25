package nl.gitaarapp.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.unit.dp
import nl.gitaarapp.audio.Motorstand
import nl.gitaarapp.kern.regels.Bloksoort
import nl.gitaarapp.oefenen.Dagstand

/** Staat altijd boven de navigatie: tempo en Start/Stop, en tijdens een blok ook de resterende tijd. */
@Composable
fun Tempobalk(
    motor: Motorstand,
    dag: Dagstand,
    bijTempo: (Int) -> Unit,
    bijStartStop: () -> Unit,
    bijPauze: () -> Unit,
    bijKlaar: () -> Unit,
    bijVolgende: (Bloksoort) -> Unit,
    bijAfsluiten: () -> Unit,
) {
    Surface(color = MaterialTheme.colorScheme.surfaceContainer) {
        Column(Modifier.fillMaxWidth()) {
            val actief = dag.sessie.actief
            val afgelopen = dag.afgelopen
            if (actief != null) {
                Blokregel(actief, dag, bijPauze, bijKlaar)
                HorizontalDivider()
            } else if (afgelopen != null) {
                Afgelopenregel(afgelopen, dag.sessie.volgende, bijVolgende, bijAfsluiten)
                HorizontalDivider()
            }
            Row(
                Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 8.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Tempoknop("−2", "Tempo 2 omlaag") { bijTempo(-2) }
                Row(
                    Modifier.weight(1f).clearAndSetSemantics { contentDescription = "Tempo ${motor.bpm} slagen per minuut" },
                    horizontalArrangement = Arrangement.Center,
                ) {
                    Text(
                        "${motor.bpm}", Modifier.alignByBaseline(),
                        style = MaterialTheme.typography.displayMedium.merge(TextStyle(fontFeatureSettings = "tnum, lnum")), maxLines = 1,
                    )
                    Text(" bpm", Modifier.alignByBaseline(), color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1)
                }
                Tempoknop("+2", "Tempo 2 omhoog") { bijTempo(2) }
                Button(
                    bijStartStop,
                    Modifier.width(108.dp).heightIn(min = 58.dp),
                    shape = MaterialTheme.shapes.medium,
                    colors = if (motor.bezig) {
                        ButtonDefaults.buttonColors(MaterialTheme.colorScheme.secondary, MaterialTheme.colorScheme.onSecondary)
                    } else {
                        ButtonDefaults.buttonColors()
                    },
                ) { Text(if (motor.bezig) "Stop" else "Start", style = MaterialTheme.typography.titleLarge) }
            }
        }
    }
}

@Composable
private fun Tempoknop(tekst: String, beschrijving: String, bijTik: () -> Unit) {
    OutlinedButton(
        bijTik,
        Modifier.defaultMinSize(minWidth = 56.dp, minHeight = 56.dp).semantics { contentDescription = beschrijving },
        shape = MaterialTheme.shapes.medium,
        contentPadding = androidx.compose.foundation.layout.PaddingValues(0.dp),
    ) { Text(tekst, Modifier.clearAndSetSemantics { }, style = MaterialTheme.typography.titleMedium) }
}

@Composable
private fun Blokregel(blok: Bloksoort, dag: Dagstand, bijPauze: () -> Unit, bijKlaar: () -> Unit) {
    Row(Modifier.fillMaxWidth().padding(start = 18.dp, end = 8.dp, top = 6.dp, bottom = 6.dp), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            Text(blok.titel, color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.labelMedium)
            Text(
                klok(dag.resterendMs) + if (dag.sessie.loopt) "" else " gepauzeerd",
                style = MaterialTheme.typography.headlineSmall.merge(TextStyle(fontFeatureSettings = "tnum, lnum")),
            )
        }
        TextButton(bijPauze, Modifier.heightIn(min = 48.dp)) { Text(if (dag.sessie.loopt) "Pauze" else "Verder") }
        TextButton(bijKlaar, Modifier.heightIn(min = 48.dp)) { Text("Klaar") }
    }
}

@Composable
private fun Afgelopenregel(blok: Bloksoort, volgende: Bloksoort?, bijVolgende: (Bloksoort) -> Unit, bijAfsluiten: () -> Unit) {
    Row(Modifier.fillMaxWidth().padding(start = 18.dp, end = 14.dp, top = 8.dp, bottom = 8.dp), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            Text("${blok.titel} klaar", color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.labelMedium)
            Text(volgende?.let { "Nu ${it.titel.replaceFirstChar(Char::lowercase)}" } ?: "Alle blokken gedaan", style = MaterialTheme.typography.titleMedium)
        }
        Button({ if (volgende != null) bijVolgende(volgende) else bijAfsluiten() }, Modifier.heightIn(min = 50.dp), shape = MaterialTheme.shapes.medium) {
            Text(if (volgende != null) "Begin" else "Opslaan")
        }
    }
}

/** Resterende tijd als 3:07, naar boven afgerond zodat 0:00 echt klaar is. */
fun klok(ms: Long): String {
    val seconden = (ms + 999) / 1000
    return "%d:%02d".format(seconden / 60, seconden % 60)
}
