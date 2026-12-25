package nl.gitaarapp.ui.schermen

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import nl.gitaarapp.kern.inhoud.Week
import nl.gitaarapp.ui.onderdelen.Akkoorddiagram
import nl.gitaarapp.ui.onderdelen.Houtkop
import nl.gitaarapp.ui.onderdelen.Zijmarge

/** Vier minuten vrij spelen: de opdracht groot in beeld en de akkoorden van de week erbij. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun MuziekInhoud(week: Week, terug: () -> Unit = {}) {
    Column(Modifier.fillMaxSize()) {
        Houtkop("Muziek maken", terug = terug)
        Column(
            Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(Zijmarge),
            verticalArrangement = Arrangement.spacedBy(22.dp),
        ) {
            Text(week.muziekOpdracht, style = MaterialTheme.typography.headlineLarge)
            Text("Nu telt alleen hoe het klinkt. De app luistert niet mee. Wil je een tik erbij, druk dan op Start.", style = MaterialTheme.typography.bodyLarge)
            FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                for (akkoord in week.schema.akkoorden.distinct()) Akkoorddiagram(akkoord, Modifier.fillMaxWidth(0.48f), naamGroot = true)
            }
        }
    }
}
