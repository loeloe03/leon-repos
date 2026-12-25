package nl.gitaarapp.kern.luisteren

import nl.gitaarapp.kern.maat.Speelplan
import nl.gitaarapp.kern.maat.Tijdlijn
import nl.gitaarapp.kern.regels.Rapport
import nl.gitaarapp.kern.regels.Tempotrap
import nl.gitaarapp.kern.regels.Verbeteraar
import nl.gitaarapp.kern.regels.Verbeterpunt
import java.util.Collections

/** Afgeronde ronde: rapport, hoogstens één verbeterpunt en het tempo voor de volgende ronde. */
data class Ronde(val nr: Int, val bpm: Int, val rapport: Rapport, val verbeterpunt: Verbeterpunt?, val volgendeBpm: Int)

/**
 * Knoopt maat en microfoon aan elkaar: haalt geplande achtsten uit de [tijdlijn], zet ze op de klok
 * van de microfoon, laat ze beoordelen en vat elke [rondeMaten] maten samen.
 */
class Meeluisteraar(
    private val plan: Speelplan,
    private val tijdlijn: Tijdlijn,
    samplerate: Int,
    strengheid: Strengheid,
    ruisvloerDb: Double,
    private val rondeMaten: Int,
    /** Slimme tempotrap; null laat het tempo met rust. */
    private val trap: Tempotrap?,
) {
    class Update(val oordelen: List<NootOordeel>, val ronde: Ronde?)

    private val luisteraar = PatroonLuisteraar(samplerate, strengheid, ruisvloerDb)
    private val verwachting = Verwachting(plan)
    private val laatsteStap = plan.patroon?.stappen?.last()?.index
    private val bpmPerMaat = HashMap<Int, Int>()
    private var volgende = 0L
    private var rondeNr = 0
    private val lopend = mutableListOf<NootOordeel>()
    private val alles = Collections.synchronizedList(ArrayList<NootOordeel>())

    /** Alle oordelen sinds het begin, voor het eindrapport. Mag van elke thread. */
    val oordelen: List<NootOordeel> get() = alles.toList()

    init {
        require(plan.trap == null) { "tijdens het luisteren beslist de slimme trap" }
    }

    /**
     * [naarMicrofoon] zet een frame van de speler om naar een frame van de microfoon, inclusief de
     * geijkte vertraging. Geeft null zolang de klokken nog niet bekend zijn.
     */
    fun verwerk(samples: FloatArray, aantal: Int, naarMicrofoon: (Long) -> Long?): Update {
        while (volgende < tijdlijn.aantal) {
            // Achterop geraakt en al overschreven: overslaan geeft geen oordeel, dus ook geen fout.
            val achtste = tijdlijn.haal(volgende)
            if (achtste != null) {
                val frame = naarMicrofoon(achtste.frame) ?: break
                bpmPerMaat[achtste.maat] = achtste.bpm
                verwachting.stap(achtste, frame)?.let(luisteraar::verwacht)
            }
            volgende++
        }
        val nieuw = luisteraar.voegToe(samples, aantal)
        var ronde: Ronde? = null
        for (oordeel in nieuw) {
            if (oordeel.maat >= (rondeNr + 1) * rondeMaten) ronde = sluitRonde() ?: ronde
            lopend += oordeel
            alles += oordeel
        }
        val laatste = nieuw.lastOrNull()
        if (laatste != null && laatste.stap == laatsteStap && laatste.maat == (rondeNr + 1) * rondeMaten - 1) ronde = sluitRonde() ?: ronde
        return Update(nieuw, ronde)
    }

    private fun sluitRonde(): Ronde? {
        val oordelen = lopend.toList()
        lopend.clear()
        val nr = rondeNr++
        if (oordelen.isEmpty()) return null
        val bpm = bpmPerMaat.getValue(oordelen.last().maat)
        val rapport = Rapport.van(oordelen)
        return Ronde(nr, bpm, rapport, Verbeteraar.van(oordelen, bpm), trap?.slim(bpm, rapport.percentageGoed) ?: bpm)
    }
}
