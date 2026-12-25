package nl.gitaarapp

import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.TestCoroutineScheduler
import nl.gitaarapp.audio.Luisterpost
import nl.gitaarapp.audio.Luisterwijze
import nl.gitaarapp.audio.Motorfase
import nl.gitaarapp.audio.Nootplek
import nl.gitaarapp.audio.Oefenmotor
import nl.gitaarapp.audio.Speelopdracht
import nl.gitaarapp.kern.geluid.SAMPLERATE
import nl.gitaarapp.kern.geluid.Snaarsynthese
import nl.gitaarapp.kern.inhoud.Akkoorden
import nl.gitaarapp.kern.inhoud.Patronen
import nl.gitaarapp.kern.inhoud.Vinger
import nl.gitaarapp.kern.luisteren.IjkFase
import nl.gitaarapp.kern.luisteren.NootOordeel
import nl.gitaarapp.kern.luisteren.Oordeel
import nl.gitaarapp.kern.luisteren.Strengheid
import nl.gitaarapp.kern.regels.Tempotrap
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import kotlin.math.abs
import kotlin.random.Random

/** Maat, klokken, ijking en luisteren aan elkaar, met een nagebootste luidspreker en microfoon. */
@OptIn(ExperimentalCoroutinesApi::class)
@RunWith(AndroidJUnit4::class)
class OefenmotorTest {
    private val tijd = TestCoroutineScheduler()
    private val dispatcher = StandardTestDispatcher(tijd)
    private val scope = CoroutineScope(SupervisorJob() + dispatcher)
    private val geluid = Nabootsing()
    private val luisterpost = Luisterpost(geluid, scope)
    private val motor = Oefenmotor(geluid, luisterpost, scope, dispatcher, geluid::nuNs)
    private val toeval = Random(4)

    @After
    fun opruimen() = scope.cancel()

    private fun draai(seconden: Double) = geluid.draai(seconden) { tijd.advanceTimeBy(10); tijd.runCurrent() }

    /** Speelt patroon 1 mee met Am: steeds de duim, [verschuivingMs] naast de tel. */
    private fun speelMee(begin: Long, bpm: Int, maten: Int, verschuivingMs: Int, laagUit: Boolean = false): (Long) -> Float {
        val achtste = SAMPLERATE * 30L / bpm
        val akkoord = Akkoorden.van("Am")
        val opname = FloatArray((achtste * 8 * (maten + 1) + 3 * SAMPLERATE).toInt())
        for (maat in 0 until maten) for (stap in Patronen.van(1).stappen) for (pluk in stap.plukken) {
            if (laagUit && stap.index == 4) continue
            val noot = Snaarsynthese.noot(akkoord.midi(pluk.snaar(akkoord))!!)
            // Een maat aftellen, dan pas tel 1.
            val plek = (achtste * (8 * (maat + 1) + stap.index) + verschuivingMs * SAMPLERATE / 1000).toInt()
            val lengte = minOf(noot.size, (4 * achtste).toInt())
            for (i in 0 until lengte) if (plek + i in opname.indices) opname[plek + i] += noot[i] * 0.4f * minOf(1f, (lengte - i) / 500f)
        }
        return { frame ->
            val i = frame - begin
            (if (i in opname.indices) opname[i.toInt()] else 0f) + toeval.nextFloat() * 0.0005f
        }
    }

    private fun ijk() {
        geluid.microfoon = { toeval.nextFloat() * 0.0005f }
        draai(2.2)
        assertEquals(IjkFase.NOOT, luisterpost.ijking.value)
        val noot = Snaarsynthese.noot(45)
        val begin = geluid.nu
        geluid.microfoon = { noot.getOrElse((it - begin).toInt()) { 0f } * 0.4f + toeval.nextFloat() * 0.0005f }
        var wacht = 0
        while (luisterpost.ijking.value != null && wacht++ < 40) draai(0.05)
        assertNull(luisterpost.ijking.value)
    }

    private fun opdracht(vertragingMs: Double, koptelefoon: Boolean, trap: Tempotrap? = null) = Speelopdracht(
        Patronen.van(1), Akkoorden.reeks("Am"), trap = trap, luisterwijze = Luisterwijze(Strengheid.STRENG, koptelefoon, vertragingMs),
    )

    @Test
    fun `luisteren na de ijking zet elke noot op de goede plek in de tijd`() {
        motor.zetTempo(80)
        motor.speel(opdracht(vertragingMs = 30.0, koptelefoon = true))
        assertEquals(Motorfase.IJKEN, motor.stand.value.fase)
        assertFalse("nog geen maat tijdens de ijking", geluid.speelt)
        ijk()
        assertEquals(Motorfase.SPEELT, motor.stand.value.fase)
        // De microfoon hoort alles 30 ms later; dat is precies de geijkte vertraging.
        geluid.microfoon = speelMee(geluid.laatsteStart, 80, maten = 4, verschuivingMs = 30)
        draai(3.0 * 5 - 0.1)
        val duim = motor.oordelen.value.getValue(Nootplek(0, Vinger.DUIM))
        assertEquals("$duim", Oordeel.GOED, duim.oordeel)
        assertTrue("$duim", abs(duim.afwijkingMs!!) < 8)
        val afgelopen = mutableListOf<NootOordeel>()
        motor.bijAfloop = { afgelopen += it }
        motor.stop()
        assertFalse(geluid.neemtOp)
        assertEquals(16, afgelopen.size)
        assertTrue("${afgelopen.map { it.oordeel }}", afgelopen.count { it.oordeel == Oordeel.GOED } >= 15)
        assertTrue(motor.eindrapport.value!!.rapport.percentageGoed!! > 95)
        assertTrue("oordelen weg na stoppen", motor.oordelen.value.isEmpty())
    }

    @Test
    fun `zonder koptelefoon klinkt na het aftellen niets en geldt de ruime stand`() {
        motor.zetTempo(80)
        motor.speel(opdracht(vertragingMs = 0.0, koptelefoon = false))
        ijk()
        val start = geluid.laatsteStart
        // 50 ms te laat: buiten Streng en Normaal, binnen Ruim.
        geluid.microfoon = speelMee(start, 80, maten = 3, verschuivingMs = 50)
        draai(3.0 * 4)
        val telEen = start + 3 * SAMPLERATE
        assertTrue("aftellen hoorbaar", geluid.gespeeld.keys.any { it in start until telEen })
        assertTrue("daarna stil", geluid.gespeeld.keys.none { it >= telEen + SAMPLERATE / 10 })
        assertEquals(Oordeel.GOED, motor.oordelen.value.getValue(Nootplek(0, Vinger.DUIM)).oordeel)
    }

    @Test
    fun `slimme trap gaat omlaag als de helft mist en geeft een verbeterpunt`() {
        motor.zetTempo(80)
        motor.speel(opdracht(0.0, koptelefoon = true, trap = Tempotrap(2, 4, 100)))
        ijk()
        geluid.microfoon = speelMee(geluid.laatsteStart, 80, maten = 4, verschuivingMs = 0, laagUit = true)
        draai(3.0 * 5 - 0.1)
        val ronde = motor.ronde.value!!
        assertEquals(75.0, ronde.rapport.percentageGoed!!, 7.0)
        assertNotNull(ronde.verbeterpunt!!.stukje)
        assertEquals(4, ronde.verbeterpunt!!.stukje!!.stap)
        assertEquals("75% houdt het tempo gelijk", 80, motor.stand.value.bpm)
        geluid.microfoon = { toeval.nextFloat() * 0.0005f }
        draai(3.0 * 4)
        assertEquals("niets gehoord: 5 omlaag", 75, motor.stand.value.bpm)
    }

    @Test
    fun `tempo verzetten, positie en onderbreking`() {
        motor.zetTempo(100)
        motor.speel(Speelopdracht(Patronen.van(3), Akkoorden.reeks("C G")))
        assertNull(motor.positie())
        draai(0.05)
        assertEquals(-1, motor.positie()!!.maat)
        draai(2.45)
        val positie = motor.positie()!!
        assertEquals(0, positie.maat)
        assertEquals("C", positie.akkoord!!.naam)
        assertEquals(0, positie.stap)
        motor.zetTempo(motor.stand.value.bpm + 2)
        assertEquals(102, motor.stand.value.bpm)
        draai(0.5)
        assertEquals(102, motor.stand.value.bpm)
        geluid.onderbreek()
        assertEquals(Motorfase.STIL, motor.stand.value.fase)
        assertNotNull(motor.melding.value)
        assertNull(motor.positie())
        assertNull("zonder luisteren geen rapport", motor.eindrapport.value)
    }

    @Test
    fun `geen geluid tijdens een telefoongesprek`() {
        geluid.magGeluid = false
        motor.speel(Speelopdracht())
        tijd.runCurrent()
        assertEquals(Motorfase.STIL, motor.stand.value.fase)
        assertTrue(motor.melding.value!!.contains("telefoongesprek"))
        motor.speel(opdracht(0.0, koptelefoon = true))
        ijkOvergeslagen()
        assertEquals(Motorfase.STIL, motor.stand.value.fase)
        assertFalse(geluid.neemtOp)
    }

    private fun ijkOvergeslagen() {
        draai(2.2)
        luisterpost.slaIjkingOver()
        tijd.runCurrent()
    }
}
