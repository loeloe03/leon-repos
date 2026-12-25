package nl.gitaarapp.ui.onderdelen

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBars
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.selection.toggleable
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import nl.gitaarapp.ui.thema.Hout

val Zijmarge = 18.dp

/**
 * Bovenkant van elk scherm: palissander, en zonder [inhoud] zes snaren van rand tot rand.
 * [actie] staat rechts, [inhoud] eronder op het hout.
 */
@Composable
fun Houtkop(
    titel: String,
    terug: (() -> Unit)? = null,
    actie: @Composable RowScope.() -> Unit = {},
    inhoud: (@Composable ColumnScope.() -> Unit)? = null,
) {
    Box(Modifier.fillMaxWidth().background(Hout.Palissander)) {
        // Met inhoud eronder zouden de snaren dwars door de tekst lopen.
        if (inhoud == null) Canvas(Modifier.matchParentSize()) {
            // Achter de tekst en dus heel zacht; de echte snaren staan in het snarenpaneel.
            for (snaar in 1..6) {
                val y = size.height * (snaar + 0.2f) / 6.7f
                drawLine(snaarkleur(snaar).copy(alpha = 0.13f), Offset(0f, y), Offset(size.width, y), SNAARDIKTE[snaar - 1].dp.toPx())
            }
        }
        Column(Modifier.windowInsetsPadding(WindowInsets.statusBars)) {
            Row(
                Modifier.fillMaxWidth().heightIn(min = 60.dp).padding(start = if (terug == null) Zijmarge else 4.dp, end = 4.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                if (terug != null) IconButton(terug) { Icon(Iconen.Terug, "Terug", tint = Hout.Vuren) }
                Text(
                    titel, Modifier.weight(1f).semantics { heading() }, color = Hout.Vuren,
                    style = MaterialTheme.typography.headlineMedium, maxLines = 2, overflow = TextOverflow.Ellipsis,
                )
                actie()
            }
            inhoud?.invoke(this)
        }
    }
}

/** Een groep instellingen of uitleg met een kopje. */
@Composable
fun Deel(titel: String, modifier: Modifier = Modifier, inhoud: @Composable ColumnScope.() -> Unit) {
    Column(modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Text(titel, Modifier.semantics { heading() }, style = MaterialTheme.typography.titleLarge)
        inhoud()
    }
}

/** Vlak voor iets dat om aandacht vraagt: een verbeterpunt, een voorstel, een melding. */
@Composable
fun Kaart(modifier: Modifier = Modifier, nadruk: Boolean = false, inhoud: @Composable ColumnScope.() -> Unit) {
    Surface(
        modifier.fillMaxWidth(),
        color = if (nadruk) MaterialTheme.colorScheme.secondaryContainer else MaterialTheme.colorScheme.surfaceContainer,
        contentColor = if (nadruk) MaterialTheme.colorScheme.onSecondaryContainer else MaterialTheme.colorScheme.onSurface,
        shape = MaterialTheme.shapes.medium,
    ) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp), content = inhoud)
    }
}

/** Kiesrij waarvan er precies één aan staat. Loopt door op een volgende regel als het niet past. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun <T> Keuzerij(opties: List<T>, gekozen: T, naam: (T) -> String, modifier: Modifier = Modifier, actief: Boolean = true, bijKeuze: (T) -> Unit) {
    FlowRow(
        modifier.fillMaxWidth().selectableGroup(),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        for (optie in opties) {
            val aan = optie == gekozen
            val kleuren = MaterialTheme.colorScheme
            Surface(
                Modifier.selectable(aan, enabled = actief, role = Role.RadioButton) { bijKeuze(optie) },
                shape = MaterialTheme.shapes.small,
                color = if (aan) kleuren.primary else kleuren.surfaceContainer,
                contentColor = if (aan) kleuren.onPrimary else kleuren.onSurface.copy(alpha = if (actief) 1f else 0.5f),
            ) {
                Box(Modifier.heightIn(min = 48.dp).padding(horizontal = 14.dp), contentAlignment = Alignment.Center) {
                    Text(naam(optie), style = MaterialTheme.typography.labelLarge)
                }
            }
        }
    }
}

/** Schakelaar met uitleg; de hele regel is het tikvlak. */
@Composable
fun Schakelregel(titel: String, uitleg: String?, aan: Boolean, modifier: Modifier = Modifier, bijWissel: (Boolean) -> Unit) {
    Row(
        modifier.fillMaxWidth().heightIn(min = 56.dp).toggleable(aan, role = Role.Switch, onValueChange = bijWissel),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Column(Modifier.weight(1f)) {
            Text(titel, style = MaterialTheme.typography.titleMedium)
            if (uitleg != null) Text(uitleg, color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodySmall)
        }
        Switch(aan, onCheckedChange = null)
    }
}

@Composable
fun Hoofdknop(tekst: String, modifier: Modifier = Modifier, actief: Boolean = true, bijTik: () -> Unit) {
    Button(bijTik, modifier.heightIn(min = 54.dp), enabled = actief, shape = MaterialTheme.shapes.medium) { Text(tekst) }
}

/** Knop zonder rand, voor de minst belangrijke keuze op een kaart. */
@Composable
fun Tekstknop(tekst: String, modifier: Modifier = Modifier, bijTik: () -> Unit) {
    TextButton(bijTik, modifier.heightIn(min = 54.dp), colors = ButtonDefaults.textButtonColors(contentColor = LocalContentColor.current)) { Text(tekst) }
}

@Composable
fun Nevenknop(tekst: String, modifier: Modifier = Modifier, actief: Boolean = true, bijTik: () -> Unit) {
    // Neemt de tekstkleur van de ondergrond over, zodat de knop ook op een gekleurde kaart leesbaar is.
    val kleur = LocalContentColor.current
    OutlinedButton(
        bijTik, modifier.heightIn(min = 50.dp), enabled = actief, shape = MaterialTheme.shapes.medium,
        colors = ButtonDefaults.outlinedButtonColors(contentColor = kleur),
        border = BorderStroke(1.dp, kleur.copy(alpha = if (actief) 0.45f else 0.15f)),
    ) { Text(tekst) }
}

/** Uitklaplijst voor lange reeksen zoals patronen en akkoordschema's. */
@Composable
fun <T> Kiezer(label: String, opties: List<T>, gekozen: T?, naam: (T) -> String, modifier: Modifier = Modifier, bijKeuze: (T) -> Unit) {
    var open by remember { mutableStateOf(false) }
    Box(modifier) {
        Surface(
            onClick = { open = true }, shape = MaterialTheme.shapes.medium, color = MaterialTheme.colorScheme.surfaceContainer,
            modifier = Modifier.fillMaxWidth(),
        ) {
            Row(Modifier.heightIn(min = 60.dp).padding(horizontal = 16.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text(label, color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.labelMedium)
                    Text(gekozen?.let(naam) ?: "Kies", style = MaterialTheme.typography.titleMedium)
                }
                Icon(Iconen.Kies, null, Modifier.size(24.dp))
            }
        }
        DropdownMenu(open, { open = false }) {
            for (optie in opties) DropdownMenuItem(
                text = { Text(naam(optie), style = MaterialTheme.typography.bodyLarge) },
                trailingIcon = if (optie == gekozen) ({ Icon(Iconen.Vink, "Gekozen") }) else null,
                onClick = {
                    open = false
                    bijKeuze(optie)
                },
            )
        }
    }
}

/** Min en plus rond een waarde. */
@Composable
fun Stapper(tekst: String, wat: String, modifier: Modifier = Modifier, bijStap: (Int) -> Unit) {
    Row(modifier, verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        Nevenknop("−", Modifier.semantics { contentDescription = "$wat lager" }) { bijStap(-1) }
        Text(tekst, style = MaterialTheme.typography.titleMedium)
        Nevenknop("+", Modifier.semantics { contentDescription = "$wat hoger" }) { bijStap(1) }
    }
}
