package nl.gitaarapp.kern

import nl.gitaarapp.kern.geluid.Notenvoorraad
import nl.gitaarapp.kern.geluid.SAMPLERATE
import nl.gitaarapp.kern.geluid.Snaarsynthese
import nl.gitaarapp.kern.inhoud.Akkoorden
import nl.gitaarapp.kern.inhoud.Noot
import nl.gitaarapp.kern.inhoud.Patronen
import nl.gitaarapp.kern.maat.Geluidskeuze
import nl.gitaarapp.kern.maat.LosseNoten
import nl.gitaarapp.kern.maat.Maatmotor
import nl.gitaarapp.kern.maat.Speelplan
import nl.gitaarapp.kern.maat.Tikreeks
import nl.gitaarapp.kern.regels.Tempotrap
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.math.abs
import kotlin.math.roundToLong

class MaatmotorTest {
    private val voorraad = Notenvoorraad()

    /** Rendert in onregelmatige blokken en meldt elke tik: het eerste geluid na stilte. */
    private fun tikken(
        motor: Maatmotor, seconden: Int, blok: Int = 441, bijBlok: (Long) -> Unit = {},
    ): List<Pair<Long, Boolean>> {
        val uit = FloatArray(blok)
        val gevonden = mutableListOf<Pair<Long, Boolean>>()
        var positie = 0L
        var stilte = 1_000
        var wachtTot = -1L
        var nuldoorgangen = 0
        var vorige = 0f
        while (positie < seconden.toLong() * SAMPLERATE) {
            bijBlok(positie)
            motor.render(uit, blok)
            for (i in 0 until blok) {
                val x = uit[i]
                if (x != 0f && stilte > 100) {
                    gevonden += positie + i to false
                    wachtTot = positie + i + 960
                    nuldoorgangen = 0
                }
                if (positie + i < wachtTot && x * vorige < 0) nuldoorgangen++
                // 20 ms: 1500 Hz geeft rond 60 nuldoorgangen, 1000 Hz rond 40.
                if (positie + i == wachtTot) gevonden[gevonden.lastIndex] = gevonden.last().first to (nuldoorgangen > 50)
                stilte = if (x == 0f) stilte + 1 else 0
                vorige = x
            }
            positie += blok
        }
        return gevonden.filter { it.first < seconden.toLong() * SAMPLERATE }
    }

    @Test
    fun `elke tik staat na tien minuten nog op de juiste sample`() {
        for (bpm in listOf(60, 97, 220)) {
            val motor = Maatmotor(Speelplan(geluid = Geluidskeuze.ALLEEN_TIK, aftellen = false), bpm, voorraad)
            val tikken = tikken(motor, 600)
            assertEquals("aantal bij $bpm", 10 * bpm, tikken.size)
            tikken.forEachIndexed { k, (frame, hoog) ->
                assertEquals("tik $k bij $bpm", (k * 60.0 * SAMPLERATE / bpm).roundToLong(), frame)
                assertEquals("hoge tik op tel 1", k % 4 == 0, hoog)
            }
        }
    }

    @Test
    fun `een nieuw tempo gaat in op de volgende achtste en drijft niet weg`() {
        val motor = Maatmotor(Speelplan(geluid = Geluidskeuze.ALLEEN_TIK, aftellen = false), 60, voorraad)
        val wissels = mapOf(3 to 97, 10 to 61, 11 to 220, 40 to 33, 90 to 143, 300 to 60)
        val gedaan = mutableListOf<Pair<Long, Int>>()
        val tikken = tikken(motor, 600, blok = 256) { positie ->
            wissels[(positie / SAMPLERATE).toInt()]?.let { bpm ->
                if (gedaan.lastOrNull()?.second != bpm) {
                    motor.zetTempo(bpm)
                    gedaan += positie to bpm
                }
            }
        }
        // Onafhankelijk narekenen: achtste voor achtste, met de wissel op de eerstvolgende grens.
        val verwacht = mutableListOf<Long>()
        var tijd = 0.0
        var bpm = 60
        var k = 0
        while (tijd.roundToLong() < 600L * SAMPLERATE) {
            if (k % 2 == 0) verwacht += tijd.roundToLong()
            // Een tempo dat vóór het blok met deze grens is gezet, geldt vanaf hier.
            gedaan.lastOrNull { it.first <= tijd.roundToLong() }?.let { bpm = it.second }
            tijd += 30.0 * SAMPLERATE / bpm
            k++
        }
        assertEquals(6, gedaan.size)
        assertEquals(verwacht, tikken.map { it.first })
    }

    @Test
    fun `de uitkomst hangt niet af van de blokgrootte`() {
        fun render(blok: Int): FloatArray {
            val plan = Speelplan(Patronen.van(5), Akkoorden.reeks("C G"))
            voorraad.bereidVoor(plan.noten())
            val motor = Maatmotor(plan, 133, voorraad)
            val alles = FloatArray(48_000 * 6)
            val uit = FloatArray(blok)
            var p = 0
            while (p < alles.size) {
                motor.render(uit, blok)
                uit.copyInto(alles, p, 0, minOf(blok, alles.size - p))
                p += blok
            }
            return alles
        }
        val a = render(64)
        val b = render(1021)
        for (i in a.indices) assertEquals("sample $i", a[i], b[i], 0f)
    }

    @Test
    fun `één maat aftellen en daarna het patroon met één akkoord per maat`() {
        val plan = Speelplan(Patronen.van(3), Akkoorden.reeks("Am G C E"))
        val motor = Maatmotor(plan, 120, voorraad)
        motor.render(FloatArray(48_000 * 10), 48_000 * 10)
        val eerste = (0L until 8).map { motor.tijdlijn.haal(it)!! }
        assertTrue(eerste.all { it.aftellen })
        val maat0 = motor.tijdlijn.haal(8)!!
        assertEquals(0, maat0.maat)
        assertEquals(96_000L, maat0.frame)
        assertEquals(listOf("Am", "G", "C", "E", "Am"), (0..4).map { plan.akkoord(it)!!.naam })
        assertNull(plan.akkoord(-1))
        assertEquals(maat0, motor.tijdlijn.op(96_000))
        assertEquals(7L, motor.tijdlijn.op(95_999)!!.volgnummer)
    }

    @Test
    fun `tempotrap gaat na het ingestelde aantal maten omhoog tot het doel`() {
        val plan = Speelplan(geluid = Geluidskeuze.ALLEEN_TIK, trap = Tempotrap(4, 4, 126))
        val motor = Maatmotor(plan, 120, voorraad)
        val perMaat = sortedMapOf<Int, MutableSet<Int>>()
        var gezien = 0L
        repeat(40) {
            motor.render(FloatArray(48_000), 48_000)
            while (gezien < motor.tijdlijn.aantal) motor.tijdlijn.haal(gezien++)!!.let { perMaat.getOrPut(it.maat) { mutableSetOf() } += it.bpm }
        }
        assertEquals(setOf(120), perMaat[3])
        assertEquals(setOf(124), perMaat[4])
        assertEquals(setOf(126), perMaat[8])
        assertEquals(setOf(126), perMaat[12])
    }

    @Test
    fun `geen tik na het aftellen als de microfoon meeluistert zonder koptelefoon`() {
        val plan = Speelplan(Patronen.van(1), Akkoorden.reeks("Am"), Geluidskeuze.ALLEEN_TIK, tikNaAftellen = false)
        val motor = Maatmotor(plan, 120, voorraad)
        val aftellen = FloatArray(96_000).also { motor.render(it, it.size) }
        assertTrue(aftellen.any { it != 0f })
        val daarna = FloatArray(96_000).also { motor.render(it, it.size) }
        assertTrue(daarna.all { it == 0f })
    }

    @Test
    fun `een tempowissel en een nieuwe noot geven geen klik`() {
        val plan = Speelplan(Patronen.van(6), Akkoorden.reeks("G D Em C"), Geluidskeuze.ALLEEN_GITAAR, aftellen = false)
        voorraad.bereidVoor(plan.noten())
        val motor = Maatmotor(plan, 100, voorraad)
        val uit = FloatArray(480_000)
        val deel = FloatArray(4_800)
        for (i in 0 until 100) {
            if (i % 13 == 5) motor.zetTempo(100 + i)
            motor.render(deel, deel.size)
            deel.copyInto(uit, i * deel.size)
        }
        assertTrue(uit.all { abs(it) <= 1f })
        // Een klik is een sprong van sample op sample die veel groter is dan de golf zelf maakt.
        val grootste = (1 until uit.size).maxOf { abs(uit[it] - uit[it - 1]) }
        assertTrue("sprong $grootste", grootste < 0.25f)
    }

    @Test
    fun `elke gebruikte noot is zuiver binnen drie cent`() {
        val midis = Akkoorden.alle.flatMap { a -> a.snaren.map { a.midi(it)!! } }.toSortedSet() + (40..76)
        midis.parallelStream().forEach { midi ->
            val klank = Snaarsynthese.noot(midi)
            val cent = 100 * (Noot.midi(gemetenFrequentie(klank, Noot.frequentie(midi))) - midi)
            assertTrue("${Noot.naam(midi)} ($midi) wijkt $cent cent af", abs(cent) < 3.0)
        }
    }

    /** Fijne zoektocht naar de piek van de grondtoon met een Hann-venster van 1 seconde. */
    private fun gemetenFrequentie(x: FloatArray, rond: Double): Double {
        val n = 48_000
        val punten = (-40..40).map { rond * Math.pow(2.0, it / 1200.0) }
        val sterkte = punten.map { f ->
            var re = 0.0
            var im = 0.0
            val w = 2 * Math.PI * f / SAMPLERATE
            for (i in 0 until n) {
                val v = x[i + 4_800] * (0.5 - 0.5 * Math.cos(2 * Math.PI * i / n))
                re += v * Math.cos(w * i)
                im += v * Math.sin(w * i)
            }
            re * re + im * im
        }
        return punten[sterkte.indexOf(sterkte.max())]
    }

    @Test
    fun `losse noten en ijktikken beginnen op tijd en houden op`() {
        voorraad.bereidVoor(listOf(57, 60, 64))
        val noten = LosseNoten(listOf(57, 60, 64), voorraad, tussenFrames = 4_000)
        val uit = FloatArray(1_000)
        var blokken = 0
        while (noten.render(uit, uit.size)) blokken++
        assertTrue(blokken in 100..200)

        val reeks = Tikreeks(4, 24_000, voorraad)
        val alles = FloatArray(200_000)
        reeks.render(alles, alles.size)
        for (nr in 0 until 4) {
            val frame = reeks.frame(nr).toInt()
            assertEquals(0f, alles[frame - 1], 0f)
            assertTrue(alles[frame] != 0f)
        }
        assertTrue(alles.drop(reeks.frame(4).toInt()).all { it == 0f })
    }
}
