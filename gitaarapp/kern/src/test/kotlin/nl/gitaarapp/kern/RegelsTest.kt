package nl.gitaarapp.kern

import nl.gitaarapp.kern.inhoud.Vinger
import nl.gitaarapp.kern.inhoud.Weken
import nl.gitaarapp.kern.luisteren.NootOordeel
import nl.gitaarapp.kern.luisteren.Oordeel
import nl.gitaarapp.kern.luisteren.Strengheid
import nl.gitaarapp.kern.regels.BewaardeDag
import nl.gitaarapp.kern.regels.Bloksoort
import nl.gitaarapp.kern.regels.Dagsessie
import nl.gitaarapp.kern.regels.Gevoel
import nl.gitaarapp.kern.regels.Logboek
import nl.gitaarapp.kern.regels.LogboekFout
import nl.gitaarapp.kern.regels.Logboekbestand
import nl.gitaarapp.kern.regels.Rapport
import nl.gitaarapp.kern.regels.Sessie
import nl.gitaarapp.kern.regels.Telling
import nl.gitaarapp.kern.regels.Temporegels
import nl.gitaarapp.kern.regels.Tempotrap
import nl.gitaarapp.kern.regels.Verbeteraar
import nl.gitaarapp.kern.regels.Voorkeuren
import nl.gitaarapp.kern.regels.Weekregels
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate
import java.time.ZoneId

class RegelsTest {
    @Test
    fun `tempo na een sessie`() {
        assertEquals(65, Temporegels.naSessie(70, Gevoel.TE_LASTIG, 84, null))
        assertEquals(73, Temporegels.naSessie(70, Gevoel.GING_GOED, 84, null))
        assertEquals(78, Temporegels.naSessie(70, Gevoel.TE_MAKKELIJK, 84, 90.0))
        assertEquals("niet boven weekdoel", 84, Temporegels.naSessie(80, Gevoel.TE_MAKKELIJK, 84, null))
        assertEquals("niet onder 40", 40, Temporegels.naSessie(42, Gevoel.TE_LASTIG, 72, null))
    }

    @Test
    fun `onder 70 procent goed gaat het tempo nooit omhoog`() {
        assertEquals(70, Temporegels.naSessie(70, Gevoel.TE_MAKKELIJK, 84, 69.9))
        assertEquals(70, Temporegels.naSessie(70, Gevoel.GING_GOED, 84, 10.0))
        assertEquals("omlaag mag wel", 65, Temporegels.naSessie(70, Gevoel.TE_LASTIG, 84, 10.0))
        assertEquals("precies 70 mag", 73, Temporegels.naSessie(70, Gevoel.GING_GOED, 84, 70.0))
    }

    @Test
    fun `volgende week alleen bij doeltempo en drie sessies`() {
        val week = Weken.van(4)
        assertEquals(5, Weekregels.voorstel(week, 72, 3, 12))
        assertNull(Weekregels.voorstel(week, 71, 9, 12))
        assertNull(Weekregels.voorstel(week, 72, 2, 12))
        assertNull(Weekregels.voorstel(Weken.van(12), 90, 5, 12))
    }

    @Test
    fun `vaste tempotrap stopt bij het doel`() {
        val trap = Tempotrap(stap = 4, maten = 4, doel = 70)
        assertEquals(69, trap.volgende(65))
        assertEquals(70, trap.volgende(69))
        assertEquals(70, trap.volgende(70))
        assertEquals("nooit omlaag", 75, trap.volgende(75))
    }

    @Test
    fun `slimme tempotrap volgt het percentage`() {
        val trap = Tempotrap(doel = 84)
        assertEquals(62, trap.slim(60, 85.0))
        assertEquals(60, trap.slim(60, 84.9))
        assertEquals(60, trap.slim(60, 60.0))
        assertEquals(55, trap.slim(60, 59.9))
        assertEquals(40, trap.slim(42, 0.0))
        assertEquals("nooit omhoog door de ondergrens", 35, trap.slim(35, 0.0))
        assertEquals("alles onzeker", 60, trap.slim(60, null))
    }

    @Test
    fun `venster is nooit groter dan 40 procent van een achtste`() {
        assertEquals(100.0, Strengheid.NORMAAL.vensterMs(60.0), 1e-9)
        assertEquals(60.0, Strengheid.NORMAAL.vensterMs(200.0), 1e-9)
        for (s in Strengheid.entries) for (bpm in 30..220) {
            assertTrue(s.vensterMs(bpm.toDouble()) <= 0.4 * 30_000 / bpm + 1e-9)
            assertTrue(s.goedMs(bpm.toDouble()) <= s.vensterMs(bpm.toDouble()))
        }
    }

    private fun noot(stap: Int, oordeel: Oordeel, ms: Double? = 0.0, vinger: Vinger = Vinger.DUIM, akkoord: String = "C") =
        NootOordeel(0, stap, akkoord, vinger, 60, oordeel, if (oordeel == Oordeel.GEMIST || oordeel == Oordeel.ONZEKER) null else ms)

    @Test
    fun `onzeker telt nooit als fout`() {
        val rapport = Rapport.van(List(3) { noot(0, Oordeel.GOED) } + List(7) { noot(1, Oordeel.ONZEKER) })
        assertEquals(100.0, rapport.percentageGoed!!, 1e-9)
        assertEquals(7, rapport.onzeker)
        assertNull(rapport.zwaksteStap)
        assertNull(Rapport.van(List(4) { noot(0, Oordeel.ONZEKER) }).percentageGoed)
        assertNull(Verbeteraar.van(List(8) { noot(0, Oordeel.ONZEKER) }, 60))
    }

    @Test
    fun `eindrapport wijst zwakste stap en akkoord aan`() {
        val oordelen = List(4) { noot(0, Oordeel.GOED, 10.0) } +
            List(4) { noot(3, if (it < 3) Oordeel.GEMIST else Oordeel.GOED, 10.0, akkoord = "F") } +
            List(4) { noot(5, if (it < 1) Oordeel.LAAT else Oordeel.GOED, 10.0) }
        val rapport = Rapport.van(oordelen)
        assertEquals(3, rapport.zwaksteStap)
        assertEquals("F", rapport.zwaksteAkkoord)
        assertEquals(100.0 * 8 / 12, rapport.percentageGoed!!, 1e-9)
        assertEquals(10.0, rapport.gemiddeldeAfwijkingMs!!, 1e-9)
    }

    @Test
    fun `verbeterpunt over timing noemt vinger, tel, milliseconden en tempo`() {
        val oordelen = List(8) { noot(0, Oordeel.GOED, 5.0) } +
            List(4) { noot(5, Oordeel.LAAT, 60.0, Vinger.MIDDEL) }
        val punt = Verbeteraar.van(oordelen, 68)!!
        assertEquals("Je middelvinger-noot op 3-en komt gemiddeld 60 ms te laat. Speel vier maten op 58 bpm.", punt.tekst)
        assertEquals(58, punt.stukje!!.bpm)
        assertEquals(5, punt.stukje.stap)
    }

    @Test
    fun `verbeterpunt over gemiste noten, andere noten en demptik`() {
        val goed = List(8) { noot(0, Oordeel.GOED) }
        val gemist = Verbeteraar.van(goed + List(4) { noot(3, Oordeel.GEMIST, vinger = Vinger.WIJS, akkoord = "F") }, 60)!!
        assertEquals("Je wijsvinger-noot op 2-en hoorde ik 4 van de 4 keer niet, vooral bij F. Speel vier maten op 50 bpm.", gemist.tekst)
        val anders = Verbeteraar.van(goed + List(4) { noot(3, Oordeel.ANDERE_NOOT, akkoord = "F") }, 60)!!
        assertTrue(anders.tekst, "andere noot, vooral bij F" in anders.tekst)
        val tik = Verbeteraar.van(goed + List(4) { noot(2, Oordeel.GEMIST, vinger = Vinger.TIK) }, 60)!!
        assertTrue(tik.tekst, tik.tekst.startsWith("Je demptik op 2 hoorde ik"))
    }

    @Test
    fun `goed gespeeld geeft geen verbeterpunt en het tempo zakt niet onder 40`() {
        assertNull(Verbeteraar.van(List(20) { noot(it % 8, Oordeel.GOED, 8.0) }, 80))
        val punt = Verbeteraar.van(List(4) { noot(1, Oordeel.GEMIST) }, 44)!!
        assertEquals(40, punt.stukje!!.bpm)
    }

    @Test
    fun `alleen echt geoefende tijd telt`() {
        val minuut = 60_000L
        var s = Dagsessie()
        assertEquals(20, Bloksoort.entries.sumOf { it.minuten })
        assertEquals(Bloksoort.WISSELS, s.volgende)
        s = s.begin(Bloksoort.WISSELS, 0)
        assertEquals(3 * minuut, s.resterend(1 * minuut))
        s = s.pauze(2 * minuut)
        assertEquals("pauze telt niet", 2 * minuut, s.totaalMs(50 * minuut))
        s = s.verder(50 * minuut)
        assertEquals(1 * minuut, s.resterend(51 * minuut))
        s = s.rondAf(51 * minuut)
        assertEquals(Bloksoort.PATROON, s.volgende)
        assertEquals(3, s.minuten(99 * minuut))
        s = s.begin(Bloksoort.PATROON, 100 * minuut).begin(Bloksoort.MUZIEK, 105 * minuut)
        assertEquals(8 * minuut, s.totaalMs(105 * minuut))
        assertFalse(Bloksoort.PATROON in s.klaar)
        assertEquals("kort oefenen is geen nul", 1, Dagsessie().begin(Bloksoort.MUZIEK, 0).minuten(9_000))
        assertEquals(0, Dagsessie().minuten(9_000))
    }

    @Test
    fun `logboek heen en terug zonder verlies en zonder dubbelen`() {
        val sessies = listOf(
            Sessie(1, 1_700_000_000_000, 3, 3, 62, 18, Gevoel.GING_GOED, "Lekker \"rustig\"", 88.5, -12.0, 20.0, 5, "F"),
            Sessie(2, 1_700_090_000_000, 3, 3, 65, 20, Gevoel.TE_LASTIG),
        )
        val terug = Logboek.lees(Logboek.schrijf(Logboekbestand(sessies = sessies, week = 3, tempos = mapOf(3 to 65))))
        assertEquals(sessies, terug.sessies)
        assertEquals(mapOf(3 to 65), terug.tempos)
        assertEquals(1, Logboek.nieuw(sessies.take(1), terug.sessies + terug.sessies).size)
    }

    @Test
    fun `een verkeerd bestand geeft een nette melding`() {
        for (tekst in listOf("", "hallo", "{}", "[1,2]", """{"versie":1,"sessies":[{"tijdMs":"x"}]}""")) {
            assertNotNull(assertThrows(LogboekFout::class.java) { Logboek.lees(tekst) }.message)
        }
        assertThrows(LogboekFout::class.java) { Logboek.lees("""{"versie":99,"sessies":[]}""") }
    }

    @Test
    fun `minuten per dag over veertien dagen in lokale tijd`() {
        val zone = ZoneId.of("Europe/Amsterdam")
        fun op(tekst: String) = java.time.LocalDateTime.parse(tekst).atZone(zone).toInstant().toEpochMilli()
        val sessies = listOf("2026-03-29T00:30:00" to 10, "2026-03-29T23:30:00" to 5, "2026-03-16T12:00:00" to 7, "2026-03-15T12:00:00" to 99)
            .map { (t, m) -> Sessie(tijdMs = op(t), week = 1, patroon = 1, bpm = 60, minuten = m, gevoel = Gevoel.GING_GOED) }
        val dagen = Logboek.minutenPerDag(sessies, LocalDate.of(2026, 3, 29), zone)
        assertEquals(14, dagen.size)
        assertEquals(15, dagen.last().second)
        assertEquals(7, dagen.first().second)
        assertEquals(22, dagen.sumOf { it.second })
    }

    @Test
    fun `telling in stukjes geeft hetzelfde rapport als in een keer`() {
        val oordelen = List(40) { i ->
            noot(i % 8, if (i % 5 == 0) Oordeel.LAAT else if (i % 7 == 0) Oordeel.ONZEKER else Oordeel.GOED).copy(afwijkingMs = i - 12.0)
        }
        val inStukjes = oordelen.chunked(7).fold(Telling()) { t, deel -> t + deel }.rapport()
        assertEquals(Rapport.van(oordelen), inStukjes)
        assertNull(Telling().rapport().percentageGoed)
    }

    @Test
    fun `voorkeuren overleven heen en weer, onbekende velden en lege bestanden`() {
        val v = Voorkeuren(
            week = 4, tempos = mapOf(4 to 63), vertragingMs = mapOf("luidspreker" to 41.5), quizfouten = mapOf("F#m" to 2),
            dag = BewaardeDag(1_700_000_000_000, 4, mapOf(Bloksoort.PATROON to 65_000L), setOf(Bloksoort.WISSELS), Bloksoort.PATROON),
        )
        assertEquals(v, Voorkeuren.lees(Voorkeuren.schrijf(v)))
        assertEquals(Voorkeuren(week = 3), Voorkeuren.lees("""{"week":3,"iets":"nieuws","strengheid":"BESTAAT_NIET"}"""))
        assertEquals(63, v.tempo(Weken.van(4)))
        assertEquals(60, v.tempo(Weken.van(1)))
        assertFalse(v.dag!!.sessie().loopt)
        assertEquals(65_000L, v.dag!!.sessie().geoefend(Bloksoort.PATROON, 99))
    }
}
