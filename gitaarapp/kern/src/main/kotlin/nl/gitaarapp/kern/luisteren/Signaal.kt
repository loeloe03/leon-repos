package nl.gitaarapp.kern.luisteren

import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.log10
import kotlin.math.max
import kotlin.math.pow
import kotlin.math.sin
import kotlin.math.sqrt

/** Radix-2 FFT voor reële invoer. Een exemplaar is niet geschikt voor meerdere threads tegelijk. */
class Fft(val n: Int) {
    private val cosinus = DoubleArray(n / 2) { cos(2 * PI * it / n) }
    private val sinus = DoubleArray(n / 2) { sin(2 * PI * it / n) }
    private val omgekeerd: IntArray
    val re = DoubleArray(n)
    val im = DoubleArray(n)

    init {
        require(n > 1 && n and (n - 1) == 0) { "macht van twee verwacht" }
        val bits = Integer.numberOfTrailingZeros(n)
        omgekeerd = IntArray(n) { Integer.reverse(it) ushr (32 - bits) }
    }

    /** Transformeert de inhoud van [re]; [im] wordt eerst op nul gezet. */
    fun voerUit() {
        java.util.Arrays.fill(im, 0.0)
        for (i in 0 until n) {
            val j = omgekeerd[i]
            if (j > i) {
                val t = re[i]
                re[i] = re[j]
                re[j] = t
            }
        }
        var helft = 1
        while (helft < n) {
            val stap = n / (2 * helft)
            var begin = 0
            while (begin < n) {
                var k = 0
                for (i in begin until begin + helft) {
                    val j = i + helft
                    val c = cosinus[k]
                    val s = sinus[k]
                    val tr = re[j] * c + im[j] * s
                    val ti = im[j] * c - re[j] * s
                    re[j] = re[i] - tr
                    im[j] = im[i] - ti
                    re[i] += tr
                    im[i] += ti
                    k += stap
                }
                begin += 2 * helft
            }
            helft *= 2
        }
    }
}

/** Laatste seconden van de microfoon, geadresseerd met het doorlopende samplenummer. */
class Ringbuffer(minimaal: Int) {
    private val grootte = Integer.highestOneBit(max(2, minimaal - 1)) * 2
    private val masker = (grootte - 1).toLong()
    private val data = FloatArray(grootte)

    /** Eerste samplenummer dat nog niet binnen is. */
    var einde = 0L
        private set

    val begin: Long get() = max(0L, einde - grootte)

    fun voegToe(samples: FloatArray, aantal: Int = samples.size) {
        for (i in 0 until aantal) data[((einde + i) and masker).toInt()] = samples[i]
        einde += aantal
    }

    /** Buiten het bereik is het stil. */
    operator fun get(nummer: Long): Float =
        if (nummer < begin || nummer >= einde) 0f else data[(nummer and masker).toInt()]
}

/**
 * Amplitudespectrum in dB van een stuk signaal, met aanvulling met nullen zodat pieken fijn af te
 * lezen zijn. De schaal is zo gekozen dat een zuivere toon hetzelfde niveau geeft bij elke lengte.
 */
class Spectrum(private val samplerate: Int, private val fft: Fft = Fft(16_384)) {
    private val vermogen = DoubleArray(fft.n / 2)
    private val binHz = samplerate.toDouble() / fft.n

    fun meet(bron: Ringbuffer, van: Long, lengte: Int) {
        val n = minOf(lengte, fft.n)
        var som = 0.0
        for (i in 0 until n) {
            val w = 0.5 - 0.5 * cos(2 * PI * (i + 0.5) / n)
            som += w
            fft.re[i] = bron[van + i] * w
        }
        java.util.Arrays.fill(fft.re, n, fft.n, 0.0)
        fft.voerUit()
        val schaal = (2 / som).pow(2)
        for (i in vermogen.indices) vermogen[i] = (fft.re[i] * fft.re[i] + fft.im[i] * fft.im[i]) * schaal
    }

    /** Sterkste punt binnen [cent] van [frequentie], in dB. */
    fun db(frequentie: Double, cent: Double = 30.0): Double {
        val ruimte = max(frequentie * (2.0.pow(cent / 1200) - 1), 0.75 * binHz)
        val laag = ((frequentie - ruimte) / binHz).toInt().coerceIn(1, vermogen.size - 2)
        val hoog = kotlin.math.ceil((frequentie + ruimte) / binHz).toInt().coerceIn(laag, vermogen.size - 2)
        var sterkst = 0.0
        for (i in laag..hoog) sterkst = max(sterkst, vermogen[i])
        return naarDb(sterkst)
    }

    fun sterksteDb(van: Double, tot: Double): Double {
        var sterkst = 0.0
        for (i in (van / binHz).toInt()..(tot / binHz).toInt().coerceAtMost(vermogen.size - 1)) sterkst = max(sterkst, vermogen[i])
        return naarDb(sterkst)
    }

    companion object {
        fun naarDb(vermogen: Double): Double = 10 * log10(vermogen + 1e-14)
    }
}

fun rmsDb(samples: FloatArray, van: Int = 0, tot: Int = samples.size): Double {
    var som = 0.0
    for (i in van until tot) som += samples[i].toDouble() * samples[i]
    return 20 * log10(sqrt(som / max(1, tot - van)) + 1e-7)
}
