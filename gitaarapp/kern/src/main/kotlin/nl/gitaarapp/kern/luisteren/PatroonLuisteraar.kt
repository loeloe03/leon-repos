package nl.gitaarapp.kern.luisteren

import nl.gitaarapp.kern.inhoud.Akkoord
import nl.gitaarapp.kern.inhoud.Vinger
import nl.gitaarapp.kern.maat.Achtste
import nl.gitaarapp.kern.maat.Speelplan
import kotlin.math.abs

data class VerwachteNoot(val snaar: Int, val midi: Int, val vinger: Vinger)

/** Eén stap uit het patroon op de klok van de microfoon. */
data class VerwachteStap(
    val frame: Long,
    val maat: Int,
    val stap: Int,
    val akkoord: String,
    val bpm: Int,
    val noten: List<VerwachteNoot>,
    val demptik: Boolean = false,
    /** Noten van eerdere stappen die nog kunnen doorklinken. */
    val klinkend: List<Int> = emptyList(),
    /** Het deel van [klinkend] dat zo kort geleden is gespeeld dat het nog bijna even hard klinkt. */
    val netGespeeld: List<Int> = emptyList(),
)

/** Vertaalt geplande achtsten naar verwachte stappen en onthoudt wat er nog kan doorklinken. */
class Verwachting(private val plan: Speelplan) {
    private class Gespeeld(val midi: Int, val frame: Long, val maximaal: Double)

    private val perSnaar = sortedMapOf<Int, Gespeeld>()

    /** Null als er op deze achtste niets gespeeld hoort te worden. */
    fun stap(achtste: Achtste, frame: Long): VerwachteStap? {
        if (achtste.aftellen) return null
        val stap = plan.patroon?.stap(achtste.stap) ?: return null
        val akkoord: Akkoord = plan.akkoord(achtste.maat) ?: return null
        val noten = stap.plukken.mapNotNull { pluk ->
            val snaar = pluk.snaar(akkoord)
            akkoord.midi(snaar, plan.instrument)?.let { VerwachteNoot(snaar, it, pluk.vinger) }
        }
        val verwacht = VerwachteStap(
            frame, achtste.maat, achtste.stap, akkoord.naam, achtste.bpm, noten, stap.demptik,
            perSnaar.values.map { it.midi },
            perSnaar.values.filter { frame - it.frame < it.maximaal }.map { it.midi },
        )
        if (stap.demptik) perSnaar.clear()
        // Een achtste duurt 30/bpm seconde; zo volgt de samplerate uit de lengte in frames.
        val halveSeconde = achtste.lengte * achtste.bpm / 30 * NET_GESPEELD_S
        noten.forEach { perSnaar[it.snaar] = Gespeeld(it.midi, frame, halveSeconde) }
        return verwacht
    }

    private companion object {
        const val NET_GESPEELD_S = 0.45
    }
}

/**
 * Beoordeelt of de verwachte noten op tijd en op toon klinken. Krijgt de microfoon binnen als
 * doorlopende stroom samples en geeft per verwachte noot precies één oordeel.
 */
class PatroonLuisteraar(
    private val samplerate: Int,
    var strengheid: Strengheid = Strengheid.NORMAAL,
    ruisvloerDb: Double = -75.0,
) {
    private val buffer = Ringbuffer(samplerate * 6)
    private val aanslagen = Aanslagzoeker(samplerate, buffer)
    private val meter = Nootmeter(samplerate, buffer)
    private val wachtrij = ArrayDeque<VerwachteStap>()
    private var laatsteAanslag = -samplerate.toLong()

    init {
        zetRuisvloer(ruisvloerDb)
    }

    val einde: Long get() = buffer.einde

    fun zetRuisvloer(db: Double) {
        aanslagen.ruisAmplitude = Math.pow(10.0, (db - RUIS_NAAR_BIN_DB) / 20)
        meter.bodemDb = db - RUIS_NAAR_BIN_DB + 6
    }

    fun verwacht(stap: VerwachteStap) {
        wachtrij.addLast(stap)
    }

    /** Voegt geluid toe en geeft de oordelen terug die daarmee rond zijn. */
    fun voegToe(samples: FloatArray, aantal: Int = samples.size): List<NootOordeel> {
        buffer.voegToe(samples, aantal)
        aanslagen.werkBij()
        val uit = mutableListOf<NootOordeel>()
        while (wachtrij.isNotEmpty() && wachtrij.first().klaarOp() <= buffer.einde) uit += beoordeel(wachtrij.removeFirst())
        return uit
    }

    /** Stop: stappen waarvoor nog niet genoeg geluid binnen is krijgen geen oordeel. */
    fun stop() = wachtrij.clear()

    private fun ms(ms: Double): Long = (ms * samplerate / 1000).toLong()

    private fun VerwachteStap.klaarOp(): Long = frame + ms(strengheid.vensterMs(bpm.toDouble()) + NALOOP_MS)

    private fun beoordeel(stap: VerwachteStap): List<NootOordeel> {
        val venster = ms(strengheid.vensterMs(stap.bpm.toDouble()))
        val alle = aanslagen.zoek(stap.frame - venster, stap.frame + venster + ms(NALOOP_MS))
        val kandidaten = alle.filter {
            abs(it.frame - stap.frame) <= venster && it.frame - laatsteAanslag > ms(MINIMALE_AFSTAND_MS)
        }
        if (stap.demptik) return listOf(demptik(stap, kandidaten, venster))
        val noten = stap.noten.map { it.midi }

        // De aanslag waarbij de verwachte noten het duidelijkst nieuw klinken hoort bij deze stap.
        var beste: Pair<Aanslag, List<Nootmeting>>? = null
        var besteScore = -1.0
        for (kandidaat in kandidaten) {
            val metingen = metingen(stap, kandidaat.frame, alle)
            val score = metingen.sumOf { it.bewijsAlles } / noten.size + 0.05 * minOf(1.0, kandidaat.sterkte)
            if (score > besteScore) {
                besteScore = score
                beste = kandidaat to metingen
            }
        }
        val (aanslag, metingen) = beste ?: return stap.noten.map { zonderAanslag(stap, it, alle) }
        laatsteAanslag = aanslag.frame
        val afwijking = (aanslag.frame - stap.frame) * 1000.0 / samplerate
        val timing = timing(afwijking, stap.bpm)
        return stap.noten.zip(metingen) { noot, meting -> oordeel(stap, noot, meting, metingen, timing, afwijking) }
    }

    private fun metingen(stap: VerwachteStap, frame: Long, alle: List<Aanslag>): List<Nootmeting> {
        val volgende = alle.firstOrNull { it.frame > frame + ms(MINIMALE_AFSTAND_MS) }?.frame ?: Long.MAX_VALUE
        meter.richt(frame, volgende)
        val noten = stap.noten.map { it.midi }
        return noten.map { meter.meet(it, noten - it, stap.klinkend) }
    }

    private fun timing(afwijkingMs: Double, bpm: Int): Oordeel = when {
        abs(afwijkingMs) <= strengheid.goedMs(bpm.toDouble()) -> Oordeel.GOED
        afwijkingMs < 0 -> Oordeel.VROEG
        else -> Oordeel.LAAT
    }

    private fun oordeel(
        stap: VerwachteStap, noot: VerwachteNoot, meting: Nootmeting, metingen: List<Nootmeting>,
        timing: Oordeel, afwijking: Double,
    ): NootOordeel {
        val anderen = metingen.filter { it !== meting }
        val samen = anderen.map { it.midi }
        val rivalen = Nootmeter.BUREN.map { noot.midi + it }.filter { it !in samen }
            .map { meter.meet(it, samen, stap.klinkend) }
        val kenmerken = Kenmerken(
            bewijs = if (meting.eigen.isEmpty()) meting.bewijsAlles else meting.bewijs,
            relatiefDb = anderen.maxOfOrNull { it.niveauDb }?.let { meting.niveauDb - it } ?: 0.0,
            overschotDb = if (meting.eigen.isEmpty()) anderen.filter { it.midi < noot.midi }.firstNotNullOfOrNull { meter.overschot(noot.midi, it.midi) } else null,
            klinktNog = meting.helderheid >= DUIDELIJK || meting.eigen.isEmpty(),
            overlapt = meting.eigen.size <= 2 && meting.bewijsAlles >= DUIDELIJK,
            rivaal = rivalen.filter { it.bewijs >= RIVAAL_BEWIJS }.map { it to it.voorsprongOp(meting) }.maxByOrNull { it.second },
        )
        return beslis(stap, noot, kenmerken, timing, afwijking)
    }

    private class Kenmerken(
        /** Hoe duidelijk de noot nieuw klinkt, 0..1. */
        val bewijs: Double,
        /** Niveau ten opzichte van de sterkste andere noot in de stap. */
        val relatiefDb: Double,
        /** Zie [Nootmeter.overschot]; null als de noot eigen boventonen heeft. */
        val overschotDb: Double?,
        /** De noot klinkt, nieuw of niet. */
        val klinktNog: Boolean,
        /** Bijna alles aan deze noot valt samen met een andere noot die ook klinkt. */
        val overlapt: Boolean,
        /** Beste noot ernaast, met zijn voorsprong in dB. */
        val rivaal: Pair<Nootmeting, Double>?,
    )

    private fun beslis(stap: VerwachteStap, noot: VerwachteNoot, k: Kenmerken, timing: Oordeel, afwijking: Double): NootOordeel {
        val voorsprong = k.rivaal?.second ?: -20.0
        return when {
            voorsprong >= ANDERE_VANAF_DB && k.rivaal!!.first.bewijs >= DUIDELIJK ->
                stap.oordeel(noot, Oordeel.ANDERE_NOOT, afwijking, k.rivaal.first.midi)
            voorsprong >= TWIJFEL_VANAF_DB -> stap.oordeel(noot, Oordeel.ONZEKER, null)
            // Een andere noot in dezelfde stap (of de dreun van de klankkast) kan dit ook verklaren.
            k.bewijs >= AANWEZIG && (k.relatiefDb < TE_ZACHT_DB || k.overschotDb.let { it != null && it < OVERSCHOT_DB }) ->
                stap.oordeel(noot, Oordeel.ONZEKER, null)
            k.bewijs >= AANWEZIG -> stap.oordeel(noot, timing, afwijking)
            // Dezelfde noot klonk net al en klinkt nog: of hij opnieuw geplukt is valt niet te horen.
            k.klinktNog && noot.midi in stap.netGespeeld -> stap.oordeel(noot, Oordeel.ONZEKER, null)
            k.bewijs < AFWEZIG && !k.overlapt -> stap.oordeel(noot, Oordeel.GEMIST, null)
            else -> stap.oordeel(noot, Oordeel.ONZEKER, null)
        }
    }

    /** Geen aanslag gevonden. Klinkt de noot toch harder dan ervoor, dan is dat onzeker en niet fout. */
    private fun zonderAanslag(stap: VerwachteStap, noot: VerwachteNoot, alle: List<Aanslag>): NootOordeel {
        val meting = metingen(stap, stap.frame, alle)[stap.noten.indexOf(noot)]
        val klinkt = meting.boventonen.count { it.stijging > STIJGT_DB && it.piek > 3 && it.db > meter.bodemDb + 6 } >= 2
        return stap.oordeel(noot, if (klinkt) Oordeel.ONZEKER else Oordeel.GEMIST, null)
    }

    private fun demptik(stap: VerwachteStap, kandidaten: List<Aanslag>, venster: Long): NootOordeel {
        val tik = VerwachteNoot(0, 0, Vinger.TIK)
        val aanslag = kandidaten.maxByOrNull { it.sterkte } ?: return stap.oordeel(tik, Oordeel.GEMIST, null)
        // De naslag van een tik die ruim te vroeg of te laat kwam mag niet zelf als tik tellen.
        val rand = venster + ms(TIK_RAND_MS)
        val sterker = aanslagen.zoek(stap.frame - rand, stap.frame + rand)
            .any { abs(it.frame - stap.frame) > venster && it.sterkte > 1.5 * aanslag.sterkte && it.frame - laatsteAanslag > ms(MINIMALE_AFSTAND_MS) }
        if (sterker) return stap.oordeel(tik, Oordeel.GEMIST, null)
        laatsteAanslag = aanslag.frame
        // Een demptik klinkt niet door. Klinken de snaren van daarnet opnieuw, dan is er geplukt.
        meter.richt(aanslag.frame, Long.MAX_VALUE, beginMs = TIK_VOORBIJ_MS)
        val toon = stap.klinkend.map { meter.meet(it, emptyList(), stap.klinkend - it).bewijs }.maxOrNull() ?: 0.0
        if (toon >= DUIDELIJK) return stap.oordeel(tik, Oordeel.GEMIST, null)
        if (toon >= AANWEZIG) return stap.oordeel(tik, Oordeel.ONZEKER, null)
        val afwijking = (aanslag.frame - stap.frame) * 1000.0 / samplerate
        return stap.oordeel(tik, timing(afwijking, stap.bpm), afwijking)
    }

    private fun VerwachteStap.oordeel(noot: VerwachteNoot, oordeel: Oordeel, afwijking: Double?, gehoord: Int? = null) =
        NootOordeel(
            maat, stap, akkoord, noot.vinger, noot.midi.takeIf { noot.vinger != Vinger.TIK }, oordeel, afwijking, gehoord,
        )

    companion object {
        const val NALOOP_MS = 225.0
        const val MINIMALE_AFSTAND_MS = 45.0
        const val TIK_VOORBIJ_MS = 70.0
        const val TIK_RAND_MS = 70.0
        const val DUIDELIJK = 0.45
        const val AANWEZIG = 0.3
        const val AFWEZIG = 0.05
        const val TE_ZACHT_DB = -14.0
        const val OVERSCHOT_DB = 3.5
        const val RIVAAL_BEWIJS = 0.3
        const val ANDERE_VANAF_DB = 6.0
        const val TWIJFEL_VANAF_DB = 2.0
        const val STIJGT_DB = 2.0

        /** Breedbandige ruis van x dB rms geeft ongeveer x - 32 dB per punt in het spectrum. */
        const val RUIS_NAAR_BIN_DB = 32.0
    }
}
