package nl.gitaarapp.ui.onderdelen

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.dp
import nl.gitaarapp.kern.inhoud.Akkoord

/** Akkoordschema zoals op papier: snaar 6 links. [gemarkeerd] zet één snaar in de aandacht. */
@Composable
fun Akkoorddiagram(
    akkoord: Akkoord,
    modifier: Modifier = Modifier,
    actief: Boolean = false,
    gemarkeerd: Int? = null,
    naamGroot: Boolean = false,
) {
    val kleuren = MaterialTheme.colorScheme
    val meter = rememberTextMeasurer(cacheSize = 16)
    val vorm = MaterialTheme.shapes.medium
    val tekstkleur = if (actief) kleuren.onPrimaryContainer else kleuren.onSurface
    Column(
        modifier
            .clip(vorm)
            .background(if (actief) kleuren.primaryContainer else Color.Transparent)
            .border(if (actief) 3.dp else 1.dp, if (actief) kleuren.primary else kleuren.outlineVariant, vorm)
            .padding(horizontal = 8.dp, vertical = 6.dp)
            .clearAndSetSemantics { contentDescription = beschrijf(akkoord) + if (actief) " Nu aan de beurt." else "" },
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text(
            akkoord.naam, color = tekstkleur,
            style = if (naamGroot) MaterialTheme.typography.displaySmall else MaterialTheme.typography.titleLarge,
        )
        Canvas(Modifier.widthIn(max = 150.dp).fillMaxWidth().aspectRatio(0.92f)) {
            val marge = size.width * 0.09f
            val boven = size.height * 0.17f
            val tussen = (size.width - 2 * marge) / 5
            val fret = (size.height - boven - 3.dp.toPx()) / FRETS
            fun x(snaar: Int) = marge + (6 - snaar) * tussen
            val eenheid = tussen / density
            for (nr in 0..FRETS) {
                drawLine(tekstkleur, Offset(x(6), boven + nr * fret), Offset(x(1), boven + nr * fret), (if (nr == 0) 4 else 1).dp.toPx())
            }
            for (snaar in 6 downTo 1) {
                val dik = snaar == gemarkeerd
                drawLine(if (dik) kleuren.primary else tekstkleur, Offset(x(snaar), boven), Offset(x(snaar), boven + FRETS * fret), (if (dik) 4f else 1.2f).dp.toPx())
                when (val f = akkoord.fret(snaar)) {
                    null -> schrijf(meter, "x", Offset(x(snaar), boven * 0.42f), tekstkleur, eenheid * 0.85f)
                    0 -> drawCircle(tekstkleur, tussen * 0.22f, Offset(x(snaar), boven * 0.45f), style = Stroke(1.6.dp.toPx()))
                    else -> drawCircle(kleuren.primary, tussen * 0.40f, Offset(x(snaar), boven + (f - 0.5f) * fret))
                }
            }
        }
    }
}

private const val FRETS = 4

private fun beschrijf(akkoord: Akkoord): String =
    "Akkoord ${akkoord.naam}. " + (6 downTo 1).joinToString(", ") { snaar ->
        "snaar $snaar " + when (val f = akkoord.fret(snaar)) {
            null -> "niet spelen"
            0 -> "open"
            else -> "fret $f"
        }
    } + "."
