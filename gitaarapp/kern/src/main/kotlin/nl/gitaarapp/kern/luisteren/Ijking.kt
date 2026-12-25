package nl.gitaarapp.kern.luisteren

import nl.gitaarapp.kern.geluid.Klanken
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.exp
import kotlin.math.roundToLong
import kotlin.math.sin
import kotlin.math.sqrt

/** Korte ijking per sessie: eerst stilte voor de ruisvloer, dan één noot voor het niveau. */
object Ijking {
    const val STILTE_SECONDEN = 2
    const val MINIMALE_AFSTAND_DB = 18.0

    /** Mediaan van blokjes van 50 ms, zodat één klik of kuch de ruisvloer niet optilt. */
    fun ruisvloerDb(samples: FloatArray, samplerate: Int): Double = blokken(samples, samplerate).let { it[it.size / 2] }

    /** Niveau van de gespeelde noot: de luidste blokjes, zonder de allerhoogste uitschieter. */
    fun niveauDb(samples: FloatArray, samplerate: Int): Double = blokken(samples, samplerate).let { it[(it.size * 0.95).toInt().coerceAtMost(it.size - 1)] }

    fun bruikbaar(ruisvloerDb: Double, niveauDb: Double): Boolean = niveauDb - ruisvloerDb >= MINIMALE_AFSTAND_DB

    private fun blokken(samples: FloatArray, samplerate: Int): List<Double> {
        // Brom onder 80 Hz telt niet mee: die stoort de herkenning ook niet.
        val a = exp(-2 * PI * 80 / samplerate)
        var vorige = 0.0
        var uit = 0.0
        val gefilterd = FloatArray(samples.size) {
            uit = a * (uit + samples[it] - vorige)
            vorige = samples[it].toDouble()
            uit.toFloat()
        }
        val blok = samplerate / 20
        return (0..samples.size - blok step blok).map { rmsDb(gefilterd, it, it + blok) }.sorted().ifEmpty { listOf(-90.0) }
    }
}

/** Vast verschil tussen het moment waarop de app iets speelt en waarop de microfoon het hoort. */
object Vertraging {
    data class Uitslag(val ms: Double, val spreidingMs: Double, val bruikbaar: Int, val totaal: Int) {
        val betrouwbaar: Boolean get() = bruikbaar >= 3 && bruikbaar * 2 >= totaal && spreidingMs <= MAX_SPREIDING_MS
    }

    const val MAX_SPREIDING_MS = 15.0
    private const val ZOEK_MS = 600

    /**
     * Zoekt elke tik van [Klanken.TIK_ANDERS_HZ] in [opname] vanaf het moment dat hij gespeeld werd.
     * [gespeeld] zijn framenummers op de klok van de opname.
     */
    fun uitTikken(opname: FloatArray, gespeeld: List<Long>, samplerate: Int): Uitslag {
        val verschillen = gespeeld.mapNotNull { frame -> zoekTik(opname, frame, samplerate)?.let { (it - frame) * 1000.0 / samplerate } }
        return samenvatten(verschillen, gespeeld.size)
    }

    /** De gebruiker tikt mee; [gehoord] en [gespeeld] staan op dezelfde klok. */
    fun uitMeetikken(gehoord: List<Long>, gespeeld: List<Long>, samplerate: Int): Uitslag {
        val afstand = gespeeld.zipWithNext { a, b -> b - a }.minOrNull() ?: samplerate.toLong()
        // Meetikken ligt rond de tik, maar de vertraging schuift alles naar later.
        val verschillen = gespeeld.mapNotNull { tik ->
            gehoord.filter { it - tik in -afstand / 4..afstand * 3 / 4 }.minByOrNull { abs(it - tik) }
                ?.let { (it - tik) * 1000.0 / samplerate }
        }
        return samenvatten(verschillen, gespeeld.size)
    }

    private fun samenvatten(verschillen: List<Double>, totaal: Int): Uitslag {
        if (verschillen.isEmpty()) return Uitslag(0.0, Double.MAX_VALUE, 0, totaal)
        val mediaan = verschillen.sorted()[verschillen.size / 2]
        val afwijkingen = verschillen.map { abs(it - mediaan) }.sorted()
        return Uitslag(mediaan, afwijkingen[afwijkingen.size / 2], verschillen.count { abs(it - mediaan) <= 2 * MAX_SPREIDING_MS }, totaal)
    }

    /** Energie rond de tikfrequentie in stappen van 0,5 ms; de tik begint waar die energie opspringt. */
    private fun zoekTik(opname: FloatArray, vanaf: Long, samplerate: Int): Long? {
        val stap = samplerate / 2000
        val venster = samplerate / 200
        val begin = (vanaf - samplerate / 20).coerceAtLeast(0)
        val aantal = ((ZOEK_MS + 50) * samplerate / 1000) / stap
        val w = 2 * PI * Klanken.TIK_ANDERS_HZ / samplerate
        val sterkte = DoubleArray(aantal) { k ->
            var re = 0.0
            var im = 0.0
            for (i in 0 until venster) {
                val x = opname.getOrElse((begin + k.toLong() * stap + i).toInt()) { 0f }
                re += x * cos(w * i)
                im += x * sin(w * i)
            }
            sqrt(re * re + im * im) / venster
        }
        val piek = sterkte.max()
        val rust = sterkte.sorted()[aantal / 4]
        if (piek < 6 * rust + 1e-6) return null
        val top = sterkte.indexOfFirst { it > 0.5 * piek }
        // Bij de helft van de piek is het venster ongeveer half gevuld met de tik.
        return (begin + top.toLong() * stap + venster * 0.5).roundToLong()
    }
}
