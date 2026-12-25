package nl.gitaarapp.ui.onderdelen

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.dp
import nl.gitaarapp.kern.hals.Drieklankvorm
import nl.gitaarapp.kern.hals.Drieklankvormen
import nl.gitaarapp.kern.inhoud.Noot
import nl.gitaarapp.ui.thema.Hout

/**
 * De hals rechtop, fret 0 boven en snaar 6 links, net als in een akkoordschema. Rij 0 is de open
 * snaar. [grondtoonTonen] uit voor de kijkquiz: anders staat het antwoord erbij.
 */
@Composable
fun Halsbeeld(
    vormen: List<Drieklankvorm>,
    gekozen: Drieklankvorm?,
    modifier: Modifier = Modifier,
    grondtoonTonen: Boolean = true,
    beschrijving: String,
    bijTik: (Drieklankvorm) -> Unit = {},
) {
    val meter = rememberTextMeasurer(cacheSize = 32)
    val huidigeTik by rememberUpdatedState(bijTik)
    Canvas(
        modifier
            .semantics { contentDescription = beschrijving }
            .pointerInput(vormen) {
                detectTapGestures { plek ->
                    val rij = size.height / RIJEN.toFloat()
                    vormen.minByOrNull { vorm -> kotlin.math.abs(vorm.frets.average() + 0.5 - plek.y / rij) }?.let { huidigeTik(it) }
                }
            },
    ) {
        val rij = size.height / RIJEN
        val links = 26.dp.toPx()
        val rechts = 8.dp.toPx()
        val breedte = size.width - links - rechts
        val tussen = breedte / 6
        fun x(snaar: Int) = links + (6 - snaar + 0.5f) * tussen
        fun y(fret: Int) = (fret + 0.5f) * rij

        // De hele hals ligt op donker hout, ook in het lichte thema: zo blijven topkam en fretnummers leesbaar.
        drawRoundRect(Hout.PalissanderDiep, size = size, cornerRadius = CornerRadius(12.dp.toPx()))
        drawRoundRect(Hout.Palissander, Offset(links, rij), Size(breedte, size.height - rij), CornerRadius(4.dp.toPx()))
        // Topkam onder de rij met open snaren.
        drawRect(Hout.VurenLicht, Offset(links, rij - 3.dp.toPx()), Size(breedte, 6.dp.toPx()))
        for (fret in 1..Drieklankvormen.HOOGSTE_FRET) {
            val onder = (fret + 1) * rij
            if (fret < Drieklankvormen.HOOGSTE_FRET) drawLine(Hout.Blank.copy(alpha = 0.75f), Offset(links, onder), Offset(links + breedte, onder), 2.dp.toPx())
        }
        for (fret in listOf(3, 5, 7, 9)) drawCircle(Hout.Vuren.copy(alpha = 0.28f), 5.dp.toPx(), Offset(links + breedte / 2, y(fret)))
        for (snaar in listOf(2, 5)) drawCircle(Hout.Vuren.copy(alpha = 0.28f), 5.dp.toPx(), Offset(x(snaar) - tussen / 2 * if (snaar == 2) 1 else -1, y(12)))
        for (snaar in 1..6) drawLine(snaarkleur(snaar), Offset(x(snaar), rij), Offset(x(snaar), size.height), SNAARDIKTE[snaar - 1].dp.toPx())
        for (fret in 0..Drieklankvormen.HOOGSTE_FRET) {
            val merk = fret in listOf(0, 3, 5, 7, 9, 12)
            schrijf(meter, "$fret", Offset(links / 2 - 2.dp.toPx(), y(fret)), Hout.Vuren.copy(alpha = if (merk) 1f else 0.72f), if (merk) 16f else 13f)
        }

        for (vorm in vormen) {
            val in_beeld = vorm == gekozen || gekozen == null
            val sterkte = if (in_beeld) 1f else 0.55f
            val punten = vorm.frets.mapIndexed { i, fret -> Offset(x(vorm.groep.snaren[i]), y(fret)) }
            punten.zipWithNext { a, b -> drawLine(Hout.Vuren.copy(alpha = sterkte), a, b, (if (vorm == gekozen) 9 else 6).dp.toPx(), StrokeCap.Round) }
            punten.forEachIndexed { i, punt ->
                val straal = minOf(rij * 0.44f, tussen * 0.46f)
                val grond = grondtoonTonen && i == vorm.grondtoonPositie
                drawCircle(Hout.PalissanderDiep, straal + 2.dp.toPx(), punt)
                drawCircle((if (grond) Hout.Turquoise else Hout.VurenLicht), straal, punt)
                if (grond) drawCircle(Hout.VurenLicht, straal - 1.dp.toPx(), punt, style = Stroke(2.5.dp.toPx()))
                if (grondtoonTonen) schrijf(meter, Noot.naam(vorm.noten[i]), punt, Hout.Inkt, 15f, FontWeight.Bold)
            }
        }
    }
}

private const val RIJEN = Drieklankvormen.HOOGSTE_FRET + 1

/** Hoogte van fret [fret] als deel van de hele hals, om knoppen ernaast te zetten. */
fun halshoogte(fret: Double): Float = ((fret + 0.5) / RIJEN).toFloat()
