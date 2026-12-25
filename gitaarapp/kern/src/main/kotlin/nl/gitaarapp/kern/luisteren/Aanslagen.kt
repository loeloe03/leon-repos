package nl.gitaarapp.kern.luisteren

import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.ln
import kotlin.math.max
import kotlin.math.sqrt

data class Aanslag(val frame: Long, val sterkte: Double)

/**
 * Vindt aanslagen met logaritmische spectral flux en een meebewegende drempel. Staat bewust
 * gevoelig: zwakke aanslagen mogen erdoor, de toonhoogte moet ze later bevestigen.
 */
class Aanslagzoeker(private val samplerate: Int, private val bron: Ringbuffer) {
    private val fft = Fft(VENSTER)
    private val hann = DoubleArray(VENSTER) { 0.5 - 0.5 * cos(2 * PI * (it + 0.5) / VENSTER) }
    private val eersteBin = (70.0 * VENSTER / samplerate).toInt().coerceAtLeast(1)
    private val laatsteBin = (7_000.0 * VENSTER / samplerate).toInt()
    private val geschiedenis = Array(TERUG) { DoubleArray(laatsteBin + 1) }
    private val flux = DoubleArray(BEWAARD)
    private var volgende = 0L

    /** Amplitude per bin die als ruis geldt; komt uit de ijking. */
    var ruisAmplitude = 2e-5

    /** Rekent alle vensters door die inmiddels helemaal binnen zijn. */
    fun werkBij() {
        while (volgende * STAP + VENSTER <= bron.einde) {
            val begin = volgende * STAP
            for (i in 0 until VENSTER) fft.re[i] = bron[begin + i] * hann[i]
            fft.voerUit()
            val nu = geschiedenis[(volgende % TERUG).toInt()]
            // De plek die straks overschreven wordt is precies TERUG vensters oud.
            var som = 0.0
            val schaal = 4.0 / VENSTER
            val drempel = 4 * ruisAmplitude
            for (k in eersteBin..laatsteBin) {
                val amplitude = schaal * sqrt(fft.re[k] * fft.re[k] + fft.im[k] * fft.im[k])
                val waarde = ln(1 + amplitude / drempel)
                if (volgende >= TERUG) som += max(0.0, waarde - nu[k])
                nu[k] = waarde
            }
            flux[(volgende % BEWAARD).toInt()] = som / (laatsteBin - eersteBin + 1)
            volgende++
        }
    }

    private fun flux(venster: Long): Double =
        if (venster < 0 || venster >= volgende || venster < volgende - BEWAARD) 0.0 else flux[(venster % BEWAARD).toInt()]

    /** Aanslagen tussen [van] en [tot], verfijnd op stappen van 1 ms en minstens 45 ms uit elkaar. */
    fun zoek(van: Long, tot: Long): List<Aanslag> {
        val eerste = (van - VENSTER) / STAP - 2
        val laatste = tot / STAP + 2
        val ruw = mutableListOf<Pair<Long, Double>>()
        for (v in max(eerste, 1L)..laatste) {
            val waarde = flux(v)
            if (waarde < BODEM) continue
            if ((v - PIEK..v + PIEK).any { flux(it) > waarde || (it < v && flux(it) == waarde) }) continue
            val omgeving = DoubleArray(OMGEVING * 2 + 1) { flux(v - OMGEVING + it) }.also { it.sort() }
            val drempel = BODEM + FACTOR * omgeving[OMGEVING]
            if (waarde > drempel) ruw += v to waarde - drempel
        }
        val minimaal = (MINIMALE_AFSTAND_S * samplerate).toLong()
        val gekozen = mutableListOf<Aanslag>()
        for ((venster, sterkte) in ruw.sortedByDescending { it.second }) {
            val frame = verfijn(venster * STAP + VENSTER * 5 / 8)
            if (gekozen.none { abs(it.frame - frame) < minimaal }) gekozen += Aanslag(frame, sterkte)
        }
        return gekozen.filter { it.frame in van..tot }.sortedBy { it.frame }
    }

    /**
     * Zoekt rond [ruw] de milliseconde waarop de energie het sterkst stijgt. Een verschilfilter
     * dempt de doorklinkende bas, zodat de tik van de nagel de plek bepaalt.
     */
    private fun verfijn(ruw: Long): Long {
        val ms = samplerate / 1000
        val rand = 18
        val punten = 2 * rand + 2 * BREED
        val begin = ruw - (rand + BREED).toLong() * ms
        val energie = DoubleArray(punten) { p ->
            var som = 0.0
            var i = begin + p.toLong() * ms
            val einde = i + ms
            while (i < einde) {
                val d = bron[i].toDouble() - bron[i - 1]
                som += d * d
                i++
            }
            som
        }
        val bodem = energie.max() * 0.01 + 1e-12
        var beste = rand
        var besteScore = -1.0
        for (p in BREED until punten - BREED) {
            var voor = 0.0
            var na = 0.0
            for (k in 0 until BREED) {
                voor += energie[p - 1 - k]
                na += energie[p + k]
            }
            val score = (na - voor) / sqrt((voor + bodem) * (na + bodem)) * sqrt(na)
            if (score > besteScore) {
                besteScore = score
                beste = p
            }
        }
        return begin + beste.toLong() * ms
    }

    companion object {
        const val VENSTER = 1024
        const val STAP = 256
        private const val TERUG = 3
        private const val BEWAARD = 2048
        private const val PIEK = 3L
        private const val OMGEVING = 14
        private const val BREED = 5
        private const val BODEM = 0.035
        private const val FACTOR = 1.6
        private const val MINIMALE_AFSTAND_S = 0.045
    }
}
