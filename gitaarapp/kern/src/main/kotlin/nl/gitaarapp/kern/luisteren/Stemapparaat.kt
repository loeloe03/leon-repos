package nl.gitaarapp.kern.luisteren

import nl.gitaarapp.kern.inhoud.Instrument
import nl.gitaarapp.kern.inhoud.Noot
import kotlin.math.abs

/** Toonhoogte van één losse noot volgens YIN, van 75 tot 1100 Hz. */
class Yin(private val samplerate: Int, val lengte: Int = 4096) {
    class Meting(val frequentie: Double, /** 0 = volmaakt periodiek. */ val onzuiverheid: Double)

    private val langste = (samplerate / 70.0).toInt() + 2
    private val kortste = (samplerate / 1_150.0).toInt()
    private val venster = lengte - langste
    private val verschil = DoubleArray(langste + 1)
    private val stuk = FloatArray(lengte)

    fun meet(bron: Ringbuffer, van: Long): Meting? {
        for (i in 0 until lengte) stuk[i] = bron[van + i]
        var som = 0.0
        verschil[0] = 1.0
        for (lag in 1..langste) {
            var d = 0.0
            for (i in 0 until venster) {
                val x = stuk[i] - stuk[i + lag]
                d += x * x
            }
            som += d
            verschil[lag] = if (som > 0) d * lag / som else 1.0
        }
        // Eerste dal dat bijna zo diep is als het diepste. Een half zo lange periode heeft bij een
        // snaar met sterke even boventonen ook een dal, maar dat is duidelijk minder diep.
        val diepste = (kortste until langste).minOf { verschil[it] }
        val grens = minOf(DREMPEL, diepste + SPELING)
        var lag = kortste
        while (lag < langste - 1 && verschil[lag] > maxOf(grens, diepste)) lag++
        while (lag + 1 < langste && verschil[lag + 1] < verschil[lag]) lag++
        if (verschil[lag] > MAXIMAAL) return null
        // Parabool door drie punten geeft een periode op fracties van een sample.
        val a = verschil[lag - 1]
        val b = verschil[lag]
        val c = verschil[lag + 1]
        val noemer = a - 2 * b + c
        val fractie = if (abs(noemer) < 1e-12) 0.0 else (0.5 * (a - c) / noemer).coerceIn(-1.0, 1.0)
        return Meting(samplerate / (lag + fractie), b)
    }

    private companion object {
        const val DREMPEL = 0.12
        const val SPELING = 0.03
        const val MAXIMAAL = 0.3
    }
}

data class Stemstand(val snaar: Int, val cent: Double, val frequentie: Double) {
    val goed: Boolean get() = abs(cent) <= GOED_CENT
    val advies: String get() = if (goed) "Goed" else if (cent < 0) "Draai omhoog" else "Draai omlaag"

    companion object {
        const val GOED_CENT = 5.0
    }
}

/** Herkent zelf de snaar, tenzij [vastOp] is gezet. Toont de mediaan van zeven metingen. */
class Stemapparaat(
    private val samplerate: Int,
    private val instrument: Instrument = Instrument.AKOESTISCH,
    ruisvloerDb: Double = -65.0,
) {
    private val buffer = Ringbuffer(samplerate)
    private val yin = Yin(samplerate)
    private val metingen = ArrayDeque<Double>()
    private var volgende = 0L
    private var stil = 0
    private val drempelDb = ruisvloerDb + 8
    private val stuk = FloatArray(yin.lengte)

    var vastOp: Int? = null
        set(waarde) {
            field = waarde
            metingen.clear()
        }

    var stand: Stemstand? = null
        private set

    fun voegToe(samples: FloatArray, aantal: Int = samples.size): Stemstand? {
        buffer.voegToe(samples, aantal)
        while (volgende + yin.lengte <= buffer.einde) {
            verwerk(volgende)
            volgende += STAP
        }
        return stand
    }

    private fun verwerk(van: Long) {
        for (i in stuk.indices) stuk[i] = buffer[van + i]
        val meting = if (rmsDb(stuk) < drempelDb) null else yin.meet(buffer, van)
        if (meting == null) {
            if (++stil > STIL_NA) {
                metingen.clear()
                stand = null
            }
            return
        }
        stil = 0
        val midi = Noot.midi(meting.frequentie)
        // Een andere snaar: opnieuw beginnen in plaats van oude en nieuwe metingen mengen.
        if (metingen.isNotEmpty() && abs(midi - mediaan()) > 0.8) {
            if (++sprongen >= 2) metingen.clear() else return
        }
        sprongen = 0
        metingen.addLast(midi)
        if (metingen.size > METINGEN) metingen.removeFirst()
        if (metingen.size < MINSTENS) return
        val midden = mediaan()
        val snaar = vastOp ?: (1..instrument.openSnaren.size).minBy { abs(midden - instrument.open(it)) }
        stand = Stemstand(snaar, 100 * (midden - instrument.open(snaar)), Noot.frequentie(midden))
    }

    private var sprongen = 0

    private fun mediaan(): Double = metingen.sorted()[metingen.size / 2]

    private companion object {
        const val STAP = 1536
        const val METINGEN = 7
        const val MINSTENS = 3
        const val STIL_NA = 20
    }
}
