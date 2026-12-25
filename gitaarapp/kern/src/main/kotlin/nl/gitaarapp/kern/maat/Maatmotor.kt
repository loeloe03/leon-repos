package nl.gitaarapp.kern.maat

import nl.gitaarapp.kern.geluid.Notenvoorraad
import nl.gitaarapp.kern.geluid.SAMPLERATE
import nl.gitaarapp.kern.inhoud.Akkoord
import nl.gitaarapp.kern.inhoud.Instrument
import nl.gitaarapp.kern.inhoud.Patroon
import nl.gitaarapp.kern.regels.Temporegels
import nl.gitaarapp.kern.regels.Tempotrap
import kotlin.math.abs
import kotlin.math.roundToLong

enum class Geluidskeuze(val naam: String) {
    GITAAR_EN_TIK("Gitaar en tik"),
    ALLEEN_GITAAR("Alleen gitaar"),
    ALLEEN_TIK("Alleen tik"),
}

/** Wat er gespeeld wordt. Zonder [patroon] is het een gewone metronoom. */
data class Speelplan(
    val patroon: Patroon? = null,
    /** Eén akkoord per maat; de reeks herhaalt zich. */
    val akkoorden: List<Akkoord> = emptyList(),
    val geluid: Geluidskeuze = Geluidskeuze.GITAAR_EN_TIK,
    val aftellen: Boolean = true,
    /** Uit bij luisteren zonder koptelefoon: na het aftellen alleen nog beeld. */
    val tikNaAftellen: Boolean = true,
    /** Vaste tempotrap. De slimme trap loopt via [Maatmotor.zetTempo]. */
    val trap: Tempotrap? = null,
    val instrument: Instrument = Instrument.AKOESTISCH,
) {
    init {
        require(patroon == null || akkoorden.isNotEmpty())
    }

    fun akkoord(maat: Int): Akkoord? =
        if (akkoorden.isEmpty() || maat < 0) null else akkoorden[maat % akkoorden.size]

    /** Alle noten die nodig zijn, om vooraf klaar te zetten. */
    fun noten(): Set<Int> = buildSet {
        val p = patroon ?: return@buildSet
        for (akkoord in akkoorden) for (stap in p.stappen) for (pluk in stap.plukken) {
            akkoord.midi(pluk.snaar(akkoord), instrument)?.let(::add)
        }
    }
}

/** Iets dat de audio-engine kan afspelen. Geeft false als het klaar is. */
interface Bron {
    fun render(uit: FloatArray, frames: Int): Boolean
}

/**
 * Rendert maat en gitaar en telt de tijd uitsluitend in samples.
 *
 * De plaats van een achtste is anker + k * lengte, met een nieuw anker bij elke tempowissel. Er
 * wordt dus niets opgeteld dat kan wegdrijven. Een nieuw tempo gaat in op de volgende achtste.
 */
class Maatmotor(
    val plan: Speelplan,
    startBpm: Int,
    private val voorraad: Notenvoorraad,
    private val samplerate: Int = SAMPLERATE,
) : Bron {
    val tijdlijn = Tijdlijn()

    @Volatile
    private var gevraagdBpm = Temporegels.begrens(startBpm)

    @Volatile
    var bpm: Int = gevraagdBpm
        private set

    /** Het tempo dat gevraagd is; de volgende achtste krijgt het. */
    val doelBpm: Int get() = gevraagdBpm

    private val snaren = Array(6) { Stem() }
    private val tik = Stem()

    private var positie = 0L
    private var volgnummer = 0L
    private var anker = 0.0
    private var sindsAnker = 0L
    private var lengte = achtsteLengte(bpm)
    private var volgendeFrame = 0L
    private var maat = if (plan.aftellen) -1 else 0
    private var stap = 0

    /** Mag van elke thread. Gaat in op de volgende achtste noot. */
    fun zetTempo(nieuw: Int) {
        gevraagdBpm = Temporegels.begrens(nieuw)
    }

    private fun achtsteLengte(bpm: Int): Double = samplerate * 30.0 / bpm

    override fun render(uit: FloatArray, frames: Int): Boolean {
        java.util.Arrays.fill(uit, 0, frames, 0f)
        var gedaan = 0
        while (gedaan < frames) {
            if (positie == volgendeFrame) startAchtste()
            val blok = minOf((frames - gedaan).toLong(), volgendeFrame - positie).toInt()
            for (snaar in snaren) snaar.meng(uit, gedaan, blok)
            tik.meng(uit, gedaan, blok)
            gedaan += blok
            positie += blok
        }
        for (i in 0 until frames) uit[i] = begrens(uit[i])
        return true
    }

    private fun startAchtste() {
        pasTrapToe()
        val nieuw = gevraagdBpm
        if (nieuw != bpm) {
            // Het onafgeronde moment blijft het anker, zodat ook afronding niet optelt.
            anker += sindsAnker * lengte
            sindsAnker = 0
            bpm = nieuw
            lengte = achtsteLengte(nieuw)
        }
        tijdlijn.voegToe(Achtste(volgnummer, positie, lengte, maat, stap, bpm))
        speel()

        volgnummer++
        sindsAnker++
        volgendeFrame = (anker + sindsAnker * lengte).roundToLong()
        stap++
        if (stap == Patroon.STAPPEN_PER_MAAT) {
            stap = 0
            maat++
        }
    }

    private fun pasTrapToe() {
        val trap = plan.trap ?: return
        if (stap == 0 && maat > 0 && maat % trap.maten == 0) gevraagdBpm = trap.volgende(gevraagdBpm)
    }

    private fun speel() {
        val aftellen = maat < 0
        val metTik = aftellen || (plan.tikNaAftellen && plan.geluid != Geluidskeuze.ALLEEN_GITAAR)
        if (metTik && stap % 2 == 0) tik.start(if (stap == 0) voorraad.tikEen else voorraad.tikAnders, 1f)

        if (aftellen || plan.geluid == Geluidskeuze.ALLEEN_TIK) return
        val huidig = plan.patroon?.stap(stap) ?: return
        val akkoord = plan.akkoord(maat) ?: return
        if (huidig.demptik) {
            for (snaar in snaren) snaar.stop()
            snaren[5].start(voorraad.demptik, 1f)
            return
        }
        for (pluk in huidig.plukken) {
            val snaar = pluk.snaar(akkoord)
            val klank = akkoord.midi(snaar, plan.instrument)?.let(voorraad::haal) ?: continue
            snaren[snaar - 1].start(klank, 1f)
        }
    }

    private fun begrens(x: Float): Float {
        val grootte = abs(x)
        if (grootte <= KNIE) return x
        val teveel = grootte - KNIE
        val zacht = KNIE + (1 - KNIE) * teveel / (teveel + (1 - KNIE))
        return if (x < 0) -zacht else zacht
    }

    private companion object {
        const val KNIE = 0.75f
    }
}

/** Speelt één klank; een nieuwe start laat de oude in 3 ms uitlopen, dus zonder klik. */
internal class Stem {
    private var klank: FloatArray? = null
    private var plek = 0
    private var sterkte = 1f
    private var oud: FloatArray? = null
    private var oudePlek = 0
    private var oudeSterkte = 0f

    fun start(nieuw: FloatArray, sterkte: Float) {
        stop()
        klank = nieuw
        plek = 0
        this.sterkte = sterkte
    }

    fun stop() {
        klank?.let {
            oud = it
            oudePlek = plek
            oudeSterkte = sterkte
        }
        klank = null
    }

    val stil: Boolean get() = klank == null && oud == null

    fun meng(uit: FloatArray, vanaf: Int, aantal: Int) {
        klank?.let { k ->
            val n = minOf(aantal, k.size - plek)
            for (i in 0 until n) uit[vanaf + i] += k[plek + i] * sterkte
            plek += n
            if (plek >= k.size) klank = null
        }
        oud?.let { k ->
            var i = 0
            while (i < aantal && oudePlek < k.size && oudeSterkte > 0f) {
                uit[vanaf + i] += k[oudePlek++] * oudeSterkte
                oudeSterkte -= AFLOOP
                i++
            }
            if (oudeSterkte <= 0f || oudePlek >= k.size) oud = null
        }
    }

    private companion object {
        const val AFLOOP = 1f / 144
    }
}

/** Een paar noten na elkaar, bijvoorbeeld een drieklank op de hals. */
class LosseNoten(
    midis: List<Int>,
    voorraad: Notenvoorraad,
    tussenFrames: Int = SAMPLERATE / 12,
) : Bron {
    private class Geplande(val frame: Long, val klank: FloatArray, val stem: Stem = Stem())

    private val gepland = midis.mapIndexedNotNull { i, midi ->
        voorraad.haal(midi)?.let { Geplande(i.toLong() * tussenFrames, it) }
    }
    private val einde = gepland.maxOfOrNull { it.frame + it.klank.size } ?: 0L
    private var positie = 0L

    override fun render(uit: FloatArray, frames: Int): Boolean {
        java.util.Arrays.fill(uit, 0, frames, 0f)
        for (noot in gepland) {
            val begin = noot.frame - positie
            if (begin in 0 until frames) {
                noot.stem.start(noot.klank, 1f)
                noot.stem.meng(uit, begin.toInt(), frames - begin.toInt())
            } else if (begin < 0) {
                noot.stem.meng(uit, 0, frames)
            }
        }
        positie += frames
        return positie < einde
    }
}

/** Tikken op vaste afstand voor het ijken van de vertraging. */
class Tikreeks(
    val aantal: Int,
    private val afstandFrames: Int,
    private val voorraad: Notenvoorraad,
    private val beginFrames: Int = afstandFrames,
) : Bron {
    private val tik = Stem()
    private var positie = 0L

    fun frame(nr: Int): Long = beginFrames + nr.toLong() * afstandFrames

    override fun render(uit: FloatArray, frames: Int): Boolean {
        java.util.Arrays.fill(uit, 0, frames, 0f)
        for (i in 0 until frames) {
            val sinds = positie + i - beginFrames
            if (sinds >= 0 && sinds % afstandFrames == 0L && sinds / afstandFrames < aantal) {
                tik.start(voorraad.tikAnders, 1f)
            }
            tik.meng(uit, i, 1)
        }
        positie += frames
        return positie < frame(aantal) + SAMPLERATE / 2
    }
}
