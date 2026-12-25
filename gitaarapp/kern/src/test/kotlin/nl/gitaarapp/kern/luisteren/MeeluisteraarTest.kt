package nl.gitaarapp.kern.luisteren

import nl.gitaarapp.kern.geluid.Notenvoorraad
import nl.gitaarapp.kern.geluid.SAMPLERATE
import nl.gitaarapp.kern.inhoud.Akkoorden
import nl.gitaarapp.kern.inhoud.Patronen
import nl.gitaarapp.kern.inhoud.Vinger
import nl.gitaarapp.kern.maat.Achtste
import nl.gitaarapp.kern.maat.Geluidskeuze
import nl.gitaarapp.kern.maat.Klok
import nl.gitaarapp.kern.maat.Maatmotor
import nl.gitaarapp.kern.maat.Speelplan
import nl.gitaarapp.kern.regels.Rapport
import nl.gitaarapp.kern.regels.Tempotrap
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test
import java.io.File
import kotlin.math.abs
import kotlin.random.Random

/** De hele keten zoals in de app: motor, tijdlijn, klokken, microfoon, oordelen, rondes en tempo. */
class MeeluisteraarTest {
    private val voorraad = Notenvoorraad()

    /**
     * Laat een speler meespelen met de motor. De microfoon loopt [micVoor] frames voor en hoort alles
     * [vertraging] frames later. [verschuiving] bepaalt per noot hoeveel ms de speler ernaast zit; null is niet spelen.
     */
    private fun oefen(
        plan: Speelplan, bpm: Int, seconden: Int, trap: Tempotrap?, rondeMaten: Int,
        micVoor: Int = 31_000, vertraging: Int = 2_640, ijking: Int = vertraging,
        verschuiving: (Achtste, VerwachteNoot) -> Double?,
    ): Pair<List<Ronde>, List<NootOordeel>> {
        val motor = Maatmotor(plan, bpm, voorraad)
        val luisteraar = Meeluisteraar(plan, motor.tijdlijn, SAMPLERATE, Strengheid.NORMAAL, -58.0, rondeMaten, trap)
        val verwachting = Verwachting(plan)
        val toeval = Random(11)
        val duur = seconden * SAMPLERATE
        val gitaar = LopendeGitaar(toeval, duur + micVoor + SAMPLERATE)
        val blok = 960
        val uit = FloatArray(blok)
        val rondes = mutableListOf<Ronde>()
        val oordelen = mutableListOf<NootOordeel>()
        var gezien = 0L
        var positie = 0
        while (positie < duur) {
            // De motor loopt 100 ms voor op de microfoon, zoals een echte buffer.
            if (positie == 0) repeat(5) { motor.render(uit, blok) }
            motor.render(uit, blok)
            while (gezien < motor.tijdlijn.aantal) {
                val achtste = motor.tijdlijn.haal(gezien++)!!
                val stap = verwachting.stap(achtste, achtste.frame) ?: continue
                for (noot in stap.noten) {
                    val ms = verschuiving(achtste, noot) ?: continue
                    gitaar.pluk(noot.snaar, noot.midi, (achtste.frame + micVoor + vertraging + ms * 48).toInt())
                }
            }
            val mic = gitaar.neem(positie, blok)
            val update = luisteraar.verwerk(mic, blok) { it + micVoor + ijking }
            oordelen += update.oordelen
            update.ronde?.let {
                rondes += it
                motor.zetTempo(it.volgendeBpm)
            }
            positie += blok
        }
        assertEquals(oordelen, luisteraar.oordelen)
        return rondes to oordelen
    }

    private fun plan(nr: Int, akkoorden: String) =
        Speelplan(Patronen.van(nr), Akkoorden.reeks(akkoorden), Geluidskeuze.ALLEEN_TIK, tikNaAftellen = false)

    @Test
    fun `goed spelen maakt het tempo hoger tot het doel`() {
        val (rondes, oordelen) = oefen(plan(6, "G D Em C"), 72, 75, Tempotrap(2, 4, 76), 4) { _, _ -> 0.0 }
        assertTrue(oordelen.count { it.oordeel == Oordeel.GOED } >= 0.95 * oordelen.size)
        assertEquals(listOf(72, 74, 76, 76), rondes.take(4).map { it.bpm })
        assertTrue(rondes.all { it.verbeterpunt == null })
    }

    @Test
    fun `een vinger die steeds te laat komt geeft precies dat verbeterpunt`() {
        val (rondes, _) = oefen(plan(5, "C G"), 68, 40, Tempotrap(2, 4, 76), 4) { achtste, noot ->
            if (achtste.stap == 5 && noot.vinger == Vinger.MIDDEL) 62.0 else 0.0
        }
        val punt = rondes.first().verbeterpunt!!
        assertTrue(punt.tekst, Regex("Je middelvinger-noot op 3-en komt gemiddeld (60|65) ms te laat\\. Speel vier maten op 58 bpm\\.").matches(punt.tekst))
        assertEquals(5, rondes.first().rapport.zwaksteStap)
    }

    @Test
    fun `stoppen met spelen verlaagt het tempo en noemt de gemiste noten`() {
        val (rondes, _) = oefen(plan(1, "Am E"), 60, 55, Tempotrap(2, 4, 84), 4) { achtste, _ -> if (achtste.maat < 4) 0.0 else null }
        assertEquals(62, rondes[0].volgendeBpm)
        assertEquals(57, rondes[1].volgendeBpm)
        assertEquals(0.0, rondes[1].rapport.percentageGoed!!, 1e-9)
        assertTrue(rondes[1].verbeterpunt!!.tekst, "hoorde ik" in rondes[1].verbeterpunt!!.tekst)
    }

    @Test
    fun `een verkeerde ijking schuift alles en dat zie je in het gemiddelde`() {
        val (_, oordelen) = oefen(plan(6, "C G"), 60, 40, null, 8, vertraging = 2_640, ijking = 0) { _, _ -> 0.0 }
        assertEquals(55.0, Rapport.van(oordelen).gemiddeldeAfwijkingMs!!, 5.0)
    }

    @Test
    fun `klok vertaalt frames en middelt schommelingen uit`() {
        val klok = Klok(48_000)
        assertFalse(klok.bekend)
        val toeval = Random(1)
        for (i in 0 until 200) klok.werkBij(i * 960L, 5_000_000_000L + i * 20_000_000L + toeval.nextLong(-1_500_000, 1_500_000))
        assertTrue(klok.bekend)
        assertTrue(abs(klok.tijdNs(480_000) - 15_000_000_000L) < 1_000_000)
        assertTrue(abs(klok.frame(klok.tijdNs(123_456)) - 123_456) <= 1)
        klok.werkBij(200 * 960L, 5_000_000_000L + 200 * 20_000_000L + 90_000_000L)
        assertTrue("sprong direct gevolgd", abs(klok.tijdNs(0) - 5_090_000_000L) < 1_000_000)
        klok.wis()
        assertFalse(klok.bekend)
    }

    @Test
    fun `label van een testopname gaat heen en terug via de bestandsnaam`() {
        val label = Testopname.MetPatroon(Patronen.van(5), Akkoorden.reeks("C G Am Em"), 60, 96_000, "Eerste poging, zacht!")
        assertEquals("patroon5_C-G-Am-Em_60bpm_start96000_eerste-poging-zacht.wav", label.bestandsnaam)
        assertEquals(label.copy(naam = "eerste-poging-zacht"), Testopname.lees(label.bestandsnaam))
        assertEquals("vrij_lage-e.wav", Testopname.Vrij("Lage E").bestandsnaam)
        assertEquals(Testopname.Vrij("lage-e"), Testopname.lees("vrij_lage-e.wav"))
        assertEquals("vrij_opname.wav", Testopname.Vrij("../..").bestandsnaam)
    }

    /**
     * Voor opnames uit het testscherm van de app: `./gradlew :kern:test -Dgitaar.opnames=map`.
     * Meldt per bestand wat de herkenning ervan maakt.
     */
    @Test
    fun `eigen opnames`() {
        val map = System.getProperty("gitaar.opnames")
        assumeTrue(map != null)
        for (bestand in File(map!!).listFiles()!!.filter { it.extension == "wav" }.sorted()) {
            val label = Testopname.lees(bestand.name) as? Testopname.MetPatroon ?: continue
            val opname = Wav.lees(bestand.readBytes())
            val plan = Speelplan(label.patroon, label.akkoorden)
            val verwachting = Verwachting(plan)
            val achtste = opname.samplerate * 30.0 / label.bpm
            val luisteraar = PatroonLuisteraar(opname.samplerate, Strengheid.RUIM, Ijking.ruisvloerDb(opname.samples, opname.samplerate).coerceAtMost(-50.0))
            var k = 0
            while (label.startFrame + (k + 1) * achtste < opname.samples.size) {
                val frame = label.startFrame + (k * achtste).toLong()
                verwachting.stap(Achtste(k.toLong(), frame, achtste, k / 8, k % 8, label.bpm), frame)?.let(luisteraar::verwacht)
                k++
            }
            val uit = luisteraar.voegToe(opname.samples)
            println(">> ${bestand.name}: ${Oordeel.entries.joinToString { o -> "${o.naam} ${uit.count { it.oordeel == o }}" }}, gemiddeld ${Rapport.van(uit).gemiddeldeAfwijkingMs} ms")
        }
    }
}

/** Zoals [Proefgitaar], maar plukken mogen tijdens het opnemen binnenkomen. */
private class LopendeGitaar(private val toeval: Random, duur: Int) {
    private val signaal = FloatArray(duur + SAMPLERATE * 4)

    fun pluk(snaar: Int, midi: Int, frame: Int) {
        // Alles wat op deze snaar nog komt vervalt: de vinger dempt hem.
        lopend[snaar]?.let { (klank, start) -> for (i in maxOf(0, frame - start) until klank.size) if (start + i < signaal.size) signaal[start + i] -= klank[i] }
        val ruw = SynthetischeBron.noot(midi, toeval).samples
        val klank = FloatArray(ruw.size) { ruw[it] * 0.4f }
        for (i in klank.indices) if (frame + i < signaal.size) signaal[frame + i] += klank[i]
        lopend[snaar] = klank to frame
    }

    private val lopend = arrayOfNulls<Pair<FloatArray, Int>>(7)

    fun neem(van: Int, aantal: Int) = FloatArray(aantal) { signaal[van + it] + toeval.nextDouble(-0.001, 0.001).toFloat() }
}
