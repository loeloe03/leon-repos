package nl.gitaarapp.ui.onderdelen

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.horizontalDrag
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.RoundRect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.compositeOver
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextMeasurer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import kotlin.math.abs
import kotlin.math.ceil

/** Een meting op een moment. */
data class Punt(val tijdMs: Long, val waarde: Double)

private val ASBREEDTE = 40.dp
private val RECHTS = 12.dp

/** Eén lijn door de tijd. Tikken of slepen kiest het dichtstbijzijnde punt; de waarde staat erboven in tekst. */
@Composable
fun Lijngrafiek(
    punten: List<Punt>,
    gekozen: Int,
    strepen: List<Int>,
    eenheid: String,
    beschrijving: String,
    modifier: Modifier = Modifier,
    hoogte: Dp = 128.dp,
    bijKeuze: (Int) -> Unit,
) {
    val kleuren = MaterialTheme.colorScheme
    val meter = rememberTextMeasurer()
    val stijl = MaterialTheme.typography.labelSmall.copy(color = kleuren.onSurfaceVariant)
    val delen = plekken(punten.map { it.tijdMs })
    Canvas(modifier.fillMaxWidth().height(hoogte).semantics { contentDescription = beschrijving }.kiesDichtstbij(delen, bijKeuze)) {
        val vak = tekenAs(strepen, eenheid, meter, stijl, kleuren.outlineVariant, onder = 10.dp.toPx())
        val hoogste = strepen.last().toFloat()
        fun plek(i: Int) = Offset(
            vak.left + 6.dp.toPx() + delen[i] * (vak.width - 12.dp.toPx()),
            vak.bottom - (punten[i].waarde.toFloat() / hoogste).coerceIn(0f, 1f) * vak.height,
        )
        val lijn = Path().apply {
            punten.indices.forEach { i -> plek(i).let { if (i == 0) moveTo(it.x, it.y) else lineTo(it.x, it.y) } }
        }
        plek(gekozen).let { drawLine(kleuren.outline, Offset(it.x, vak.top), Offset(it.x, vak.bottom), 1.dp.toPx()) }
        drawPath(lijn, kleuren.primary, style = Stroke(2.dp.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round))
        // Bij veel sessies alleen het gekozen punt en het laatste, anders wordt de lijn een kralenketting.
        val los = punten.size <= 16
        for (i in punten.indices) if (los || i == gekozen || i == punten.lastIndex) {
            val straal = if (i == gekozen) 6.dp.toPx() else 4.dp.toPx()
            drawCircle(kleuren.background, straal + 2.dp.toPx(), plek(i))
            drawCircle(kleuren.primary, straal, plek(i))
        }
    }
}

/** Staven per dag. [labels] staan eronder. */
@Composable
fun Staafgrafiek(
    waarden: List<Int>,
    labels: List<String>,
    gekozen: Int,
    strepen: List<Int>,
    beschrijving: String,
    modifier: Modifier = Modifier,
    hoogte: Dp = 148.dp,
    bijKeuze: (Int) -> Unit,
) {
    val kleuren = MaterialTheme.colorScheme
    val meter = rememberTextMeasurer()
    val stijl = MaterialTheme.typography.labelSmall.copy(color = kleuren.onSurfaceVariant)
    val midden = waarden.indices.map { (it + 0.5f) / waarden.size }
    Canvas(modifier.fillMaxWidth().height(hoogte).semantics { contentDescription = beschrijving }.kiesDichtstbij(midden, bijKeuze)) {
        val vak = tekenAs(strepen, "", meter, stijl, kleuren.outlineVariant, onder = 24.dp.toPx())
        val breedte = minOf(vak.width / waarden.size - 4.dp.toPx(), 18.dp.toPx())
        for ((i, waarde) in waarden.withIndex()) {
            val x = vak.left + midden[i] * vak.width
            if (waarde > 0) {
                val top = vak.bottom - waarde.toFloat() / strepen.last() * vak.height
                val rond = CornerRadius(4.dp.toPx().coerceAtMost((vak.bottom - top) / 2))
                drawPath(
                    Path().apply { addRoundRect(RoundRect(Rect(x - breedte / 2, top, x + breedte / 2, vak.bottom), topLeft = rond, topRight = rond)) },
                    if (i == gekozen) kleuren.primary else kleuren.primary.copy(alpha = 0.55f).compositeOver(kleuren.background),
                )
            }
            val tekst = meter.measure(labels[i], if (i == gekozen) stijl.copy(color = kleuren.onBackground) else stijl)
            drawText(tekst, topLeft = Offset(x - tekst.size.width / 2f, vak.bottom + 6.dp.toPx()))
        }
    }
}

/** Ronde streepwaarden van 0 tot net boven [hoogste], met [stap] ertussen en hoogstens vier stappen. */
fun strepen(hoogste: Double, stap: Int): List<Int> {
    var s = stap
    while (ceil(hoogste / s) > 4) s *= 2
    val aantal = ceil(hoogste / s).toInt().coerceAtLeast(2)
    return (0..aantal).map { it * s }
}

/** Plaats van elk moment tussen 0 en 1. Vallen ze samen, dan op gelijke afstand. */
private fun plekken(tijden: List<Long>): List<Float> {
    val duur = tijden.last() - tijden.first()
    return tijden.indices.map { i ->
        if (duur > 0) ((tijden[i] - tijden.first()).toDouble() / duur).toFloat() else (i + 0.5f) / tijden.size
    }
}

private fun DrawScope.tekenAs(strepen: List<Int>, eenheid: String, meter: TextMeasurer, stijl: TextStyle, kleur: Color, onder: Float): Rect {
    val vak = Rect(Offset(ASBREEDTE.toPx(), 8.dp.toPx()), Size(size.width - ASBREEDTE.toPx() - RECHTS.toPx(), size.height - 8.dp.toPx() - onder))
    for (streep in strepen) {
        val y = vak.bottom - streep.toFloat() / strepen.last() * vak.height
        drawLine(kleur, Offset(vak.left, y), Offset(vak.right, y), 1.dp.toPx())
        val tekst = meter.measure("$streep$eenheid", stijl)
        drawText(tekst, topLeft = Offset(vak.left - tekst.size.width - 6.dp.toPx(), y - tekst.size.height / 2f))
    }
    return vak
}

@Composable
private fun Modifier.kiesDichtstbij(plekken: List<Float>, bijKeuze: (Int) -> Unit): Modifier {
    val nu by rememberUpdatedState(plekken)
    val kies by rememberUpdatedState(bijKeuze)
    return pointerInput(Unit) {
        val links = ASBREEDTE.toPx()
        val breedte = size.width - links - RECHTS.toPx()
        fun naar(x: Float) {
            val deel = (x - links) / breedte
            nu.indices.minByOrNull { abs(nu[it] - deel) }?.let(kies)
        }
        awaitEachGesture {
            val neer = awaitFirstDown()
            naar(neer.position.x)
            // Opzij slepen loopt langs de punten; op en neer blijft gewoon scrollen.
            horizontalDrag(neer.id) { naar(it.position.x) }
        }
    }
}
