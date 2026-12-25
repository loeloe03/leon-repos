package nl.gitaarapp.kern.geluid

import nl.gitaarapp.kern.inhoud.Noot
import java.util.concurrent.ConcurrentHashMap
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.exp
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sin
import kotlin.random.Random

const val SAMPLERATE = 48_000

object Klanken {
    const val TIK_MS = 50
    const val TIK_EEN_HZ = 1500.0
    const val TIK_ANDERS_HZ = 1000.0

    /** Kort sinussignaal. De allereerste sample is al hoorbaar, zodat de tik exact op zijn plek begint. */
    fun tik(frequentie: Double, samplerate: Int = SAMPLERATE): FloatArray {
        val n = samplerate * TIK_MS / 1000
        val inloop = samplerate / 2000.0
        return FloatArray(n) { i ->
            val omhullende = min(1.0, (i + 1) / inloop) * exp(-5.0 * i / n) * min(1.0, (n - i) / (4 * inloop))
            (0.6 * omhullende * sin(2 * PI * frequentie * (i + 0.5) / samplerate)).toFloat()
        }
    }

    /** Korte doffe klap voor de demptik. */
    fun demptik(samplerate: Int = SAMPLERATE): FloatArray {
        val toeval = Random(7)
        val n = samplerate * 60 / 1000
        var laag = 0.0
        return FloatArray(n) { i ->
            laag += 0.25 * (toeval.nextDouble(-1.0, 1.0) - laag)
            (0.9 * laag * exp(-9.0 * i / n) * min(1.0, i / 24.0)).toFloat()
        }
    }
}

/** Snaarsynthese volgens Karplus-Strong met plukplaats, afstemming op fracties en een lichte klankkast. */
object Snaarsynthese {
    fun noot(midi: Int, samplerate: Int = SAMPLERATE, seconden: Double = 2.8): FloatArray =
        noot(Noot.frequentie(midi), samplerate, seconden, Random(midi * 31 + 5))

    fun noot(
        frequentie: Double,
        samplerate: Int,
        seconden: Double,
        toeval: Random,
        plukplaats: Double = 0.18,
        helderheid: Double = 0.55,
    ): FloatArray {
        // Een laagdoorlaat met gewicht s geeft (1 - s) sample vertraging; de rest is een fractie.
        val s = 0.5 + 0.35 * min(1.0, frequentie / 700.0)
        val periode = samplerate / frequentie - (1 - s)
        var lengte = periode.toInt()
        var fractie = periode - lengte
        if (fractie < 0.2) {
            lengte -= 1
            fractie += 1.0
        }
        val allpass = (1 - fractie) / (1 + fractie)
        val t60 = (5.5 * (110.0 / frequentie).pow(0.45)).coerceIn(1.6, 6.0)
        val verlies = 10.0.pow(-3.0 / (t60 * frequentie))

        val lijn = aanslag(lengte, plukplaats, helderheid, toeval)
        val n = (samplerate * seconden).toInt()
        val uit = FloatArray(n)
        var index = 0
        var vorigeLijn = 0.0
        var vorigeIn = 0.0
        var vorigeUit = 0.0
        for (i in 0 until n) {
            val x = lijn[index]
            uit[i] = x.toFloat()
            val gefilterd = verlies * (s * x + (1 - s) * vorigeLijn)
            vorigeLijn = x
            val y = allpass * gefilterd + vorigeIn - allpass * vorigeUit
            vorigeIn = gefilterd
            vorigeUit = y
            lijn[index] = y
            index = if (index + 1 == lengte) 0 else index + 1
        }
        return afwerken(uit, samplerate)
    }

    private fun aanslag(lengte: Int, plukplaats: Double, helderheid: Double, toeval: Random): DoubleArray {
        val ruis = DoubleArray(lengte)
        var laag = 0.0
        repeat(2) {
            for (i in 0 until lengte) {
                if (it == 0) ruis[i] = toeval.nextDouble(-1.0, 1.0)
                laag += helderheid * (ruis[i] - laag)
                ruis[i] = laag
            }
        }
        // Kam op de plukplaats: boventonen met een knoop op die plek vallen weg.
        val afstand = max(1, (lengte * plukplaats).toInt())
        val kam = DoubleArray(lengte) { ruis[it] - 0.9 * ruis[Math.floorMod(it - afstand, lengte)] }
        val gemiddeld = kam.average()
        return DoubleArray(lengte) { kam[it] - gemiddeld }
    }

    private fun afwerken(signaal: FloatArray, samplerate: Int): FloatArray {
        // Eén brede resonantie rond 190 Hz geeft wat klankkast zonder de toon te verkleuren.
        val r = exp(-PI * 90.0 / samplerate)
        val a1 = 2 * r * kotlin.math.cos(2 * PI * 190.0 / samplerate)
        val a2 = -r * r
        var y1 = 0.0
        var y2 = 0.0
        var piek = 1e-9
        for (i in signaal.indices) {
            val y = signaal[i] * (1 - r) + a1 * y1 + a2 * y2
            y2 = y1
            y1 = y
            signaal[i] = (signaal[i] + 1.2 * y).toFloat()
            piek = max(piek, abs(signaal[i].toDouble()))
        }
        val schaal = 0.32 / piek
        val uitloop = samplerate / 10
        val inloop = samplerate / 1000
        for (i in signaal.indices) {
            val rand = min(min(1.0, (i + 1.0) / inloop), min(1.0, (signaal.size - i).toDouble() / uitloop))
            signaal[i] = (signaal[i] * schaal * rand).toFloat()
        }
        return signaal
    }
}

/** Vooraf gegenereerde noten. [bereidVoor] hoort op een werkthread, [haal] op de audiothread. */
class Notenvoorraad(private val samplerate: Int = SAMPLERATE) {
    private val noten = ConcurrentHashMap<Int, FloatArray>()

    val tikEen: FloatArray = Klanken.tik(Klanken.TIK_EEN_HZ, samplerate)
    val tikAnders: FloatArray = Klanken.tik(Klanken.TIK_ANDERS_HZ, samplerate)
    val demptik: FloatArray = Klanken.demptik(samplerate)

    fun bereidVoor(midis: Collection<Int>) {
        midis.forEach { midi -> noten.computeIfAbsent(midi) { Snaarsynthese.noot(it, samplerate) } }
    }

    /** Genereert niets: een ontbrekende noot is stil in plaats van een hapering. */
    fun haal(midi: Int): FloatArray? = noten[midi]
}
