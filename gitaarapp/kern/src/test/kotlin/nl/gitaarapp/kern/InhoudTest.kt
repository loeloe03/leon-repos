package nl.gitaarapp.kern

import nl.gitaarapp.kern.hals.Drieklank
import nl.gitaarapp.kern.hals.Drieklankvormen
import nl.gitaarapp.kern.hals.Omkering
import nl.gitaarapp.kern.hals.Quizbak
import nl.gitaarapp.kern.hals.Snarengroep
import nl.gitaarapp.kern.inhoud.Akkoorden
import nl.gitaarapp.kern.inhoud.Akkoordschemas
import nl.gitaarapp.kern.inhoud.Instrument
import nl.gitaarapp.kern.inhoud.Noot
import nl.gitaarapp.kern.inhoud.Patronen
import nl.gitaarapp.kern.inhoud.Stap
import nl.gitaarapp.kern.inhoud.Weken
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.random.Random

class InhoudTest {
    @Test
    fun `akkoordgrepen geven de juiste tonen`() {
        val tonen = mapOf(
            "C" to setOf("C", "E", "G"), "G" to setOf("G", "B", "D"), "D" to setOf("D", "F#", "A"),
            "A" to setOf("A", "C#", "E"), "E" to setOf("E", "G#", "B"), "Am" to setOf("A", "C", "E"),
            "Em" to setOf("E", "G", "B"), "Dm" to setOf("D", "F", "A"), "F" to setOf("F", "A", "C"),
        )
        assertEquals(tonen.keys, Akkoorden.alle.map { it.naam }.toSet())
        for (akkoord in Akkoorden.alle) {
            val klinkt = akkoord.snaren.map { Noot.naam(akkoord.midi(it)!!) }.toSet()
            assertEquals(akkoord.naam, tonen[akkoord.naam], klinkt)
        }
    }

    @Test
    fun `elk patroon is op elk akkoord speelbaar`() {
        assertEquals((1..10).toList(), Patronen.alle.map { it.nr })
        for (patroon in Patronen.alle) for (akkoord in Akkoorden.alle) for (stap in patroon.stappen) {
            val snaren = stap.plukken.map { it.snaar(akkoord) }
            assertEquals("dubbele snaar in ${patroon.naam}", snaren.size, snaren.toSet().size)
            snaren.forEach { assertTrue("${patroon.naam} ${akkoord.naam} $it", akkoord.midi(it) != null) }
        }
    }

    @Test
    fun `schema heeft twaalf weken met oplopend tempo`() {
        assertEquals((1..12).toList(), Weken.alle.map { it.nr })
        Weken.alle.forEach { assertTrue(it.startBpm < it.doelBpm) }
        assertEquals(11, Akkoordschemas.alle.size)
        assertEquals("Am G F E", Weken.van(12).schema.naam)
    }

    @Test
    fun `tellen heten zoals je ze uitspreekt`() {
        assertEquals(listOf("1", "1-en", "2", "2-en", "3", "3-en", "4", "4-en"), (0..7).map(Stap::telnaam))
    }

    @Test
    fun `Am op de hoge snaren bevat de bekende vormen`() {
        val vormen = Drieklankvormen.van(Drieklank.van("Am"), Snarengroep.HOOG).map { it.fretnaam }
        assertTrue(vormen.toString(), vormen.containsAll(listOf("2-1-0", "5-5-5", "9-10-8")))
    }

    @Test
    fun `alle vormen zijn gesloten, volledig en binnen twaalf frets`() {
        for (grond in 0..11) for (mineur in listOf(false, true)) for (groep in Snarengroep.entries) {
            val drieklank = Drieklank(grond, mineur)
            val vormen = Drieklankvormen.van(drieklank, groep)
            assertTrue("$drieklank $groep", vormen.size >= 2)
            for (vorm in vormen) {
                assertEquals(drieklank.tonen.toSet(), vorm.noten.map { it % 12 }.toSet())
                assertEquals(vorm.noten.sorted(), vorm.noten)
                assertTrue("gesloten", vorm.noten.last() - vorm.noten.first() < 12)
                assertTrue(vorm.frets.all { it in 0..12 })
                assertEquals(drieklank.grondtoon, vorm.noten[vorm.grondtoonPositie] % 12)
                vorm.noten.forEachIndexed { i, noot ->
                    assertEquals(noot, Instrument.AKOESTISCH.open(groep.snaren[i]) + vorm.frets[i])
                }
                assertEquals(drieklank.tonen[Omkering.entries.indexOf(vorm.omkering)], vorm.noten.first() % 12)
            }
        }
    }

    @Test
    fun `elke week heeft minstens drie vormen voor de drieklanktaak`() {
        for (week in Weken.alle) {
            val vormen = Drieklankvormen.van(Drieklank.van(week.drieklank), week.drieklankSnaren)
            assertTrue("week ${week.nr}: ${vormen.map { it.fretnaam }}", vormen.size >= 3)
        }
    }

    @Test
    fun `foute drieklanken komen in de quiz vaker terug`() {
        val vormen = listOf("C", "Am", "G", "Em").flatMap { Drieklankvormen.van(Drieklank.van(it), Snarengroep.HOOG) }
        val bak = Quizbak(vormen, toeval = Random(3))
        repeat(3) { bak.verwerk(Drieklank.van("Em"), goed = false) }
        val telling = (1..4000).map { bak.volgende() }.groupingBy { it.goedeAntwoord }.eachCount()
        assertTrue(telling.toString(), telling.getValue("Em") > 3 * telling.getValue("C"))
        repeat(3) { bak.verwerk(Drieklank.van("Em"), goed = true) }
        assertEquals(1, bak.gewicht("Em"))
    }

    @Test
    fun `quizvraag heeft vier verschillende antwoorden met het goede erbij`() {
        val bak = Quizbak(Drieklankvormen.van(Drieklank.van("D"), Snarengroep.MIDDEN), toeval = Random(1))
        repeat(50) {
            val vraag = bak.volgende()
            assertEquals(4, vraag.antwoorden.toSet().size)
            assertTrue(vraag.goedeAntwoord in vraag.antwoorden && "Dm" in vraag.antwoorden)
        }
    }
}
