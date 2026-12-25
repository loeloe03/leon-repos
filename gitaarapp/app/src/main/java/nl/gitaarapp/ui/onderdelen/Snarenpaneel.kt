package nl.gitaarapp.ui.onderdelen

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.RoundRect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.clipPath
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextMeasurer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import nl.gitaarapp.audio.Nootplek
import nl.gitaarapp.audio.Speelpositie
import nl.gitaarapp.kern.inhoud.Akkoord
import nl.gitaarapp.kern.inhoud.Patroon
import nl.gitaarapp.kern.inhoud.Stap
import nl.gitaarapp.kern.inhoud.Vinger
import nl.gitaarapp.kern.luisteren.NootOordeel
import nl.gitaarapp.kern.luisteren.Oordeel
import nl.gitaarapp.ui.thema.Figtree
import nl.gitaarapp.ui.thema.Hout
import nl.gitaarapp.ui.thema.ZillaSlab
import nl.gitaarapp.ui.thema.kleur

private val SNAARNAMEN = listOf("e", "B", "G", "D", "A", "E")

/** Dikte van snaar 1 t/m 6 in dp. */
internal val SNAARDIKTE = listOf(1.2f, 1.6f, 2.1f, 2.6f, 3.2f, 3.9f)

internal fun snaarkleur(snaar: Int): Color = if (snaar >= 4) Hout.Omwonden else Hout.Blank

/**
 * Zes snaren (dun boven, zoals in tabs) met acht kolommen. [positie] wordt alleen tijdens het
 * tekenen gelezen, zodat de cursor elk beeldje beweegt zonder het scherm opnieuw op te bouwen.
 */
@Composable
fun Snarenpaneel(
    patroon: Patroon,
    akkoord: Akkoord,
    oordelen: Map<Nootplek, NootOordeel>,
    positie: () -> Speelpositie?,
    modifier: Modifier = Modifier,
) {
    val meter = rememberTextMeasurer(cacheSize = 64)
    val beschrijving = beschrijf(patroon, akkoord)
    Canvas(modifier.fillMaxWidth().height(272.dp).semantics { contentDescription = beschrijving }) {
        val links = 26.dp.toPx()
        val onder = 40.dp.toPx()
        val kolom = (size.width - links - 6.dp.toPx()) / Patroon.STAPPEN_PER_MAAT
        val rij = (size.height - onder) / 6
        fun x(stap: Double) = (links + (stap + 0.5) * kolom).toFloat()
        fun y(snaar: Int) = (snaar - 0.5f) * rij

        val nu = positie()
        if (nu != null) {
            drawRoundRect(
                Hout.Vuren.copy(alpha = if (nu.aftellen) 0.10f else 0.20f),
                Offset(links + nu.stap * kolom, 0f), Size(kolom, size.height), CornerRadius(8.dp.toPx()),
            )
        }

        for (snaar in 1..6) {
            drawLine(snaarkleur(snaar), Offset(links, y(snaar)), Offset(size.width, y(snaar)), SNAARDIKTE[snaar - 1].dp.toPx())
            schrijf(meter, SNAARNAMEN[snaar - 1], Offset(links / 2, y(snaar)), Hout.Vuren.copy(alpha = 0.8f), 14f)
        }

        for (stap in 0 until Patroon.STAPPEN_PER_MAAT) {
            val opTel = stap % 2 == 0
            val actief = nu?.stap == stap
            schrijf(
                meter, if (opTel) "${stap / 2 + 1}" else "en", Offset(x(stap.toDouble()), size.height - onder / 2),
                if (actief) Hout.Turquoise else Hout.Vuren.copy(alpha = if (opTel) 1f else 0.7f),
                if (opTel) 22f else 15f, slab = opTel,
            )
        }

        if (nu != null && !nu.aftellen) {
            // De lijn raakt het midden van een kolom precies als die noot klinkt.
            val plek = (nu.stap + 0.5 + nu.fractie) % Patroon.STAPPEN_PER_MAAT - 0.5
            drawLine(Hout.Turquoise, Offset(x(plek), 0f), Offset(x(plek), size.height - onder), 3.dp.toPx(), StrokeCap.Round)
        }

        for (stap in patroon.stappen) {
            val midden = x(stap.index.toDouble())
            if (stap.demptik) {
                demptik(meter, midden, y(1), y(6), oordelen[Nootplek(stap.index, Vinger.TIK)]?.oordeel)
            }
            for (pluk in stap.plukken) {
                val snaar = pluk.snaar(akkoord)
                noot(
                    meter, Offset(midden, y(snaar)), minOf(kolom - 3.dp.toPx(), 44.dp.toPx()), pluk.vinger.teken,
                    akkoord.fret(snaar)?.toString() ?: "x", oordelen[Nootplek(stap.index, pluk.vinger)]?.oordeel,
                )
            }
        }
    }
}

/** Links de vinger, rechts de fret. */
private fun DrawScope.noot(meter: TextMeasurer, midden: Offset, breedte: Float, vinger: String, fret: String, oordeel: Oordeel?) {
    val hoogte = 29.dp.toPx()
    val vlak = Rect(midden.x - breedte / 2, midden.y - hoogte / 2, midden.x + breedte / 2, midden.y + hoogte / 2)
    val vorm = Path().apply { addRoundRect(RoundRect(vlak, CornerRadius(8.dp.toPx()))) }
    clipPath(vorm) {
        drawRect(Hout.VurenLicht, vlak.topLeft, vlak.size)
        drawRect(Hout.Vuren, vlak.topLeft, Size(breedte / 2, hoogte))
    }
    schrijf(meter, vinger, Offset(midden.x - breedte / 4, midden.y), Hout.Inkt, 18f, dikte = FontWeight.Bold)
    schrijf(meter, fret, Offset(midden.x + breedte / 4, midden.y), Hout.Inkt, 18f, dikte = FontWeight.Bold)
    if (oordeel != null) {
        drawPath(vorm, oordeel.kleur, style = Stroke(3.dp.toPx()))
        oordeelteken(oordeel, Offset(vlak.right - 3.dp.toPx(), vlak.top - 1.dp.toPx()), 9.dp.toPx())
    }
}

private fun DrawScope.demptik(meter: TextMeasurer, x: Float, boven: Float, onder: Float, oordeel: Oordeel?) {
    val half = 14.dp.toPx()
    val vlak = Rect(x - half, boven - half, x + half, onder + half)
    drawRoundRect(Hout.PalissanderDiep, vlak.topLeft, vlak.size, CornerRadius(half))
    drawRoundRect(oordeel?.kleur ?: Hout.Vuren, vlak.topLeft, vlak.size, CornerRadius(half), Stroke((if (oordeel == null) 1.5f else 3f).dp.toPx()))
    schrijf(meter, "x", vlak.center, Hout.Vuren, 24f, dikte = FontWeight.Bold)
    if (oordeel != null) oordeelteken(oordeel, Offset(vlak.right - 3.dp.toPx(), vlak.top + 3.dp.toPx()), 9.dp.toPx())
}

/** Elk oordeel heeft een eigen teken, zodat kleur nooit het enige verschil is. */
fun DrawScope.oordeelteken(oordeel: Oordeel, midden: Offset, straal: Float) {
    drawCircle(Hout.PalissanderDiep, straal + 1.5.dp.toPx(), midden)
    drawCircle(oordeel.kleur, straal, midden)
    val r = straal * 0.52f
    val lijn = Stroke(straal * 0.26f, cap = StrokeCap.Round)
    fun p(dx: Float, dy: Float) = Offset(midden.x + dx * r, midden.y + dy * r)
    fun streep(a: Offset, b: Offset) = drawLine(Hout.Inkt, a, b, lijn.width, StrokeCap.Round)
    fun driehoek(richting: Float) = drawPath(
        Path().apply {
            moveTo(p(richting, 0f).x, p(richting, 0f).y)
            lineTo(p(-0.6f * richting, -0.95f).x, p(-0.6f * richting, -0.95f).y)
            lineTo(p(-0.6f * richting, 0.95f).x, p(-0.6f * richting, 0.95f).y)
            close()
        },
        Hout.Inkt,
    )
    when (oordeel) {
        Oordeel.GOED -> {
            streep(p(-0.9f, 0.1f), p(-0.2f, 0.75f))
            streep(p(-0.2f, 0.75f), p(0.95f, -0.7f))
        }
        Oordeel.VROEG -> driehoek(-1f)
        Oordeel.LAAT -> driehoek(1f)
        Oordeel.ANDERE_NOOT -> {
            streep(p(-0.8f, -0.4f), p(0.8f, -0.4f))
            streep(p(-0.8f, 0.4f), p(0.8f, 0.4f))
            streep(p(-0.45f, 0.95f), p(0.45f, -0.95f))
        }
        Oordeel.GEMIST -> {
            streep(p(-0.75f, -0.75f), p(0.75f, 0.75f))
            streep(p(-0.75f, 0.75f), p(0.75f, -0.75f))
        }
        Oordeel.ONZEKER -> {
            drawPath(
                Path().apply {
                    moveTo(p(-0.55f, -0.45f).x, p(-0.55f, -0.45f).y)
                    cubicTo(p(-0.5f, -1.2f).x, p(-0.5f, -1.2f).y, p(0.75f, -1.15f).x, p(0.75f, -1.15f).y, p(0.55f, -0.35f).x, p(0.55f, -0.35f).y)
                    cubicTo(p(0.45f, 0f).x, p(0.45f, 0f).y, p(0f, 0f).x, p(0f, 0f).y, p(0f, 0.4f).x, p(0f, 0.4f).y)
                },
                Hout.Inkt, style = lijn,
            )
            drawCircle(Hout.Inkt, lijn.width * 0.65f, p(0f, 1f))
        }
    }
}

internal fun DrawScope.schrijf(
    meter: TextMeasurer, tekst: String, midden: Offset, kleur: Color, grootte: Float,
    dikte: FontWeight = FontWeight.SemiBold, slab: Boolean = false,
) {
    // Vaste maat ten opzichte van de tekening: groter schalen zou de noten over elkaar duwen.
    val stijl = TextStyle(color = kleur, fontSize = (grootte / fontScale).sp, fontWeight = dikte, fontFamily = if (slab) ZillaSlab else Figtree)
    val uit = meter.measure(tekst, stijl, softWrap = false)
    drawText(uit, topLeft = Offset(midden.x - uit.size.width / 2f, midden.y - uit.size.height / 2f))
}

private fun beschrijf(patroon: Patroon, akkoord: Akkoord): String {
    val stappen = patroon.stappen.joinToString(". ") { stap ->
        val wat = if (stap.demptik) "demptik" else stap.plukken.joinToString(" en ") { pluk ->
            val snaar = pluk.snaar(akkoord)
            "${pluk.vinger.naam} op snaar $snaar" + (akkoord.fret(snaar)?.let { if (it == 0) ", open" else ", fret $it" } ?: "")
        }
        "Tel ${Stap.telnaam(stap.index)}: $wat"
    }
    return "Patroon ${patroon.naam} op ${akkoord.naam}. $stappen."
}
