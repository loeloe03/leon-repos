package nl.gitaarapp.kern.luisteren

import nl.gitaarapp.kern.geluid.SAMPLERATE
import nl.gitaarapp.kern.geluid.Snaarsynthese
import nl.gitaarapp.kern.inhoud.Noot
import java.io.File
import java.util.concurrent.ConcurrentHashMap
import kotlin.math.PI
import kotlin.math.exp
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sin
import kotlin.random.Random

/** Levert losse noten voor de testset. [aanzet] is het samplenummer waarop de aanslag begint. */
interface Klankbron {
    class Klank(val samples: FloatArray, val aanzet: Int)

    fun noot(midi: Int, toeval: Random): Klank
}

/** Gesimuleerde snaar met wisselende plukplaats, helderheid, ontstemming en nageltik. */
object SynthetischeBron : Klankbron {
    private const val VARIANTEN = 6
    private val cache = ConcurrentHashMap<Int, Klankbron.Klank>()

    override fun noot(midi: Int, toeval: Random): Klankbron.Klank {
        val variant = toeval.nextInt(VARIANTEN)
        return cache.computeIfAbsent(midi * 100 + variant) {
            val eigen = Random(it * 977 + 13)
            val cent = eigen.nextDouble(-7.0, 7.0)
            val klank = Snaarsynthese.noot(
                Noot.frequentie(midi + cent / 100), SAMPLERATE, 3.0, eigen,
                plukplaats = eigen.nextDouble(0.08, 0.32), helderheid = eigen.nextDouble(0.3, 0.85),
            )
            for (i in 0 until 300) klank[i] += (eigen.nextDouble(-0.05, 0.05) * exp(-i / 70.0)).toFloat()
            Klankbron.Klank(klank, 0)
        }
    }
}

/** Opnames van een echte gitaar: een map met `<midi>.wav`, 48 kHz mono. Alleen als die er is. */
class Opnamebron(private val map: File) : Klankbron {
    private val cache = ConcurrentHashMap<Int, Klankbron.Klank>()

    override fun noot(midi: Int, toeval: Random): Klankbron.Klank {
        val cent = toeval.nextInt(-3, 4) * 2
        return cache.computeIfAbsent(midi * 100 + cent + 50) {
            // Ontbreekt een noot aan de rand, dan de dichtstbijzijnde opname verstemmen.
            val bestaand = generateSequence(0) { if (it <= 0) 1 - it else -it }.map { midi + it }.first { File(map, "$it.wav").exists() }
            val ruw = Wav.lees(File(map, "$bestaand.wav").readBytes()).samples
            val factor = 2.0.pow((cent + 100 * (midi - bestaand)) / 1200.0)
            val n = min((ruw.size / factor).toInt() - 2, SAMPLERATE * 4)
            val klank = FloatArray(n) { i ->
                val p = i * factor
                val k = p.toInt()
                (ruw[k] + (p - k) * (ruw[k + 1] - ruw[k])).toFloat() * 0.45f
            }
            Klankbron.Klank(klank, aanzet(klank))
        }
    }

    /** Eerste milliseconde waarin het niveau boven 4% van de piek komt. */
    private fun aanzet(x: FloatArray): Int {
        val piek = x.maxOf { kotlin.math.abs(it) }
        return x.indexOfFirst { kotlin.math.abs(it) > 0.04f * piek }.coerceAtLeast(0)
    }
}

/** Een gitaar die als geheel [cent] te hoog of te laag staat. */
class Ontstemd private constructor(private val bron: Klankbron, private val cent: Int) : Klankbron {
    private val cache = ConcurrentHashMap<Klankbron.Klank, Klankbron.Klank>()

    override fun noot(midi: Int, toeval: Random): Klankbron.Klank = cache.computeIfAbsent(bron.noot(midi, toeval)) { k ->
        val factor = 2.0.pow(cent / 1200.0)
        Klankbron.Klank(
            FloatArray((k.samples.size / factor).toInt() - 2) { i ->
                val p = i * factor
                val n = p.toInt()
                (k.samples[n] + (p - n) * (k.samples[n + 1] - k.samples[n])).toFloat()
            },
            (k.aanzet / factor).toInt(),
        )
    }

    companion object {
        private val gemaakt = ConcurrentHashMap<Pair<Klankbron, Int>, Ontstemd>()
        fun van(bron: Klankbron, cent: Int): Klankbron =
            if (cent == 0) bron else gemaakt.computeIfAbsent(bron to cent) { Ontstemd(bron, cent) }
    }
}

/** Speelt plukken op zes snaren en maakt er een microfoonopname van met ruis, galm en telefoonklank. */
class Proefgitaar(private val bron: Klankbron, private val toeval: Random, duurFrames: Int) {
    private val droog = FloatArray(duurFrames)
    private val snaren = arrayOfNulls<Klinkend>(7)

    private class Klinkend(val klank: Klankbron.Klank, val start: Int, val sterkte: Float)

    fun pluk(snaar: Int, midi: Int, frame: Int, sterkteDb: Double) {
        dempSnaar(snaar, frame)
        snaren[snaar] = Klinkend(bron.noot(midi, toeval), frame, 10.0.pow(sterkteDb / 20).toFloat())
    }

    /** Schrijft de noot die nu klinkt tot [frame] weg, met een korte uitloop. */
    fun dempSnaar(snaar: Int, frame: Int) {
        val k = snaren[snaar] ?: return
        snaren[snaar] = null
        val uitloop = SAMPLERATE * 8 / 1000
        val begin = k.start - k.klank.aanzet
        val n = min(k.klank.samples.size, frame - begin + uitloop)
        for (i in 0 until n) {
            val doel = begin + i
            if (doel !in droog.indices) continue
            val over = frame - doel
            val demping = if (over >= 0) 1f else 1f + over.toFloat() / uitloop
            droog[doel] += k.klank.samples[i] * k.sterkte * demping
        }
    }

    /** Een snaar die niet doorklinkt: alleen een korte plop. */
    fun dof(frame: Int, toeval: Random) {
        val hz = toeval.nextDouble(150.0, 400.0)
        for (i in 0 until SAMPLERATE / 10) {
            val doel = frame + i
            if (doel in droog.indices) {
                droog[doel] += (0.12 * exp(-i / 500.0) * (sin(2 * PI * hz * i / SAMPLERATE) + toeval.nextDouble(-0.4, 0.4))).toFloat()
            }
        }
    }

    fun demptik(frame: Int, sterkteDb: Double) {
        for (snaar in 1..6) dempSnaar(snaar, frame)
        val sterkte = 10.0.pow(sterkteDb / 20)
        var laag = 0.0
        for (i in 0 until SAMPLERATE * 70 / 1000) {
            laag += 0.2 * (toeval.nextDouble(-1.0, 1.0) - laag)
            val doel = frame + i
            if (doel in droog.indices) {
                val klop = 0.25 * sin(2 * PI * 140 * i / SAMPLERATE)
                droog[doel] += (sterkte * (laag + klop) * 0.5 * exp(-i / 700.0) * min(1.0, i / 20.0)).toFloat()
            }
        }
    }

    /** [ruisDb] is het ruisniveau (rms) ten opzichte van vol; [galm] het deel dat de kamer teruggeeft. */
    fun opname(ruisDb: Double = -62.0, galm: Double = 0.15, laagafMs: Double = 1.2): FloatArray {
        for (snaar in 1..6) dempSnaar(snaar, droog.size)
        val nat = FloatArray(droog.size)
        // Kamer: twaalf losse weerkaatsingen en een uitdovende staart uit terugkoppelende lijnen.
        val lijnen = intArrayOf(1_427, 1_811, 2_203, 2_689).map { FloatArray(it) }
        val terug = lijnen.map { 10.0.pow(-3.0 * it.size / SAMPLERATE / 0.4).toFloat() }
        for (i in droog.indices) {
            var som = 0f
            lijnen.forEachIndexed { l, lijn ->
                val p = i % lijn.size
                val uit = lijn[p]
                som += uit
                lijn[p] = droog[i] + uit * terug[l]
            }
            nat[i] = droog[i] + (galm * som / 2).toFloat()
        }
        // Telefoonmicrofoon: laag valt weg. Eerste orde, kantelpunt rond 130 Hz.
        val a = exp(-1000.0 / (laagafMs * SAMPLERATE))
        var vorigeIn = 0.0
        var uit = 0.0
        var roze = 0.0
        val ruis = 10.0.pow(ruisDb / 20)
        for (i in nat.indices) {
            uit = a * (uit + nat[i] - vorigeIn)
            vorigeIn = nat[i].toDouble()
            val wit = toeval.nextDouble(-1.0, 1.0) * 1.73
            roze += 0.05 * (wit - roze)
            val brom = 0.3 * sin(2 * PI * 50 * i / SAMPLERATE)
            nat[i] = (uit + ruis * (0.6 * wit + 3.0 * roze + brom)).toFloat()
        }
        return nat
    }
}
