package nl.gitaarapp

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.TestCoroutineScheduler
import nl.gitaarapp.audio.Luisterpost
import nl.gitaarapp.audio.Oefenmotor
import nl.gitaarapp.audio.Uitgang
import nl.gitaarapp.kern.regels.Bloksoort
import nl.gitaarapp.kern.regels.Gevoel
import nl.gitaarapp.kern.regels.Voorkeuren
import nl.gitaarapp.oefenen.Oefenregie
import nl.gitaarapp.oefenen.Opgeslagen
import nl.gitaarapp.oefenen.Sessiebeheer
import nl.gitaarapp.opslag.Bewaarplaats
import nl.gitaarapp.opslag.SessieDao
import nl.gitaarapp.opslag.SessieRij
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@OptIn(ExperimentalCoroutinesApi::class)
@RunWith(AndroidJUnit4::class)
class SessiebeheerTest {
    private class Geheugenopslag : androidx.datastore.core.DataStore<Voorkeuren> {
        private val stand = MutableStateFlow(Voorkeuren())
        override val data: Flow<Voorkeuren> = stand
        override suspend fun updateData(transform: suspend (t: Voorkeuren) -> Voorkeuren): Voorkeuren = transform(stand.value).also { stand.value = it }
    }

    private class Geheugendao : SessieDao {
        val rijen = MutableStateFlow<List<SessieRij>>(emptyList())
        override fun alle(): Flow<List<SessieRij>> = rijen.map { it.sortedByDescending { r -> r.tijdMs } }
        override suspend fun alleNu() = rijen.value
        override suspend fun voegToe(rij: SessieRij): Long {
            rijen.value += rij.copy(id = rijen.value.size + 1L)
            return rijen.value.size.toLong()
        }
        override suspend fun voegToe(rijen: List<SessieRij>) = rijen.forEach { voegToe(it) }
        override suspend fun verwijder(id: Long) { rijen.value = rijen.value.filter { it.id != id } }
    }

    private val tijd = TestCoroutineScheduler()
    private val dispatcher = StandardTestDispatcher(tijd)
    private val scope = CoroutineScope(SupervisorJob() + dispatcher)
    private val geluid = Nabootsing()
    private val dao = Geheugendao()
    private val opslag = Geheugenopslag()
    private val uitgang = MutableStateFlow(Uitgang.LUIDSPREKER)

    private inner class App {
        val bewaarplaats = Bewaarplaats(opslag, dao, scope)
        val motor = Oefenmotor(geluid, Luisterpost(geluid, scope), scope, dispatcher, geluid::nuNs)
        val regie = Oefenregie(motor, bewaarplaats, uitgang, { false }, scope)
        val beheer = Sessiebeheer(motor, regie, bewaarplaats, scope, { tijd.currentTime }, { 1_760_000_000_000 + tijd.currentTime })
        init { tijd.runCurrent() }
    }

    private fun wacht(seconden: Int) = tijd.advanceTimeBy(seconden * 1000L).also { tijd.runCurrent() }

    @After
    fun opruimen() = scope.cancel()

    @Test
    fun `blokken zetten alles klaar en tellen alleen echte oefentijd`() {
        val app = App()
        app.beheer.begin(Bloksoort.WISSELS)
        wacht(60)
        assertEquals(60, app.motor.stand.value.bpm)
        assertEquals(listOf("Am", "E"), app.motor.stand.value.opdracht!!.akkoorden.map { it.naam })
        assertEquals(180_000.0, app.beheer.stand.value.resterendMs.toDouble(), 300.0)
        app.beheer.pauze()
        assertFalse(geluid.speelt)
        wacht(600)
        app.beheer.verder()
        wacht(170)
        assertEquals(Bloksoort.WISSELS, app.beheer.stand.value.sessie.actief)
        assertTrue(geluid.speelt)
        wacht(11)
        val na = app.beheer.stand.value
        assertNull(na.sessie.actief)
        assertEquals(Bloksoort.WISSELS, na.afgelopen)
        assertEquals(Bloksoort.PATROON, na.sessie.volgende)
        assertEquals(4, na.minuten)

        app.beheer.begin(Bloksoort.PATROON)
        wacht(90)
        assertEquals(1, app.motor.stand.value.opdracht!!.patroon!!.nr)
        assertEquals(84, app.motor.stand.value.opdracht!!.trap!!.doel)
        app.beheer.klaar()
        assertEquals("4 min + 1,5 min", 6, app.beheer.stand.value.minuten)
    }

    @Test
    fun `opslaan bewaart de sessie, past het tempo aan en begint schoon`() {
        val app = App()
        app.beheer.begin(Bloksoort.PATROON)
        wacht(125)
        var uit: Opgeslagen? = null
        scope.launch { uit = app.beheer.bewaar(Gevoel.TE_MAKKELIJK, "  lekker  ") }
        tijd.runCurrent()
        assertEquals(68, uit!!.nieuwBpm)
        val rij = dao.rijen.value.single().sessie()
        assertEquals(listOf(1, 1, 60, 2), listOf(rij.week, rij.patroon, rij.bpm, rij.minuten))
        assertEquals("lekker", rij.notitie)
        assertNull(rij.percentageGoed)
        assertEquals(68, app.bewaarplaats.nu.tempos[1])
        assertEquals(68, app.motor.stand.value.bpm)
        assertNull(app.bewaarplaats.nu.dag)
        assertEquals(0, app.beheer.stand.value.minuten)
        assertNull(app.beheer.stand.value.begonnenOpMs)
    }

    @Test
    fun `een afgebroken app houdt de geoefende tijd en komt gepauzeerd terug`() {
        val app = App()
        app.beheer.begin(Bloksoort.DRIEKLANKEN)
        wacht(100)
        app.beheer.pauze()
        tijd.runCurrent()
        val opnieuw = App()
        assertEquals(Bloksoort.DRIEKLANKEN, opnieuw.beheer.stand.value.sessie.actief)
        assertFalse(opnieuw.beheer.stand.value.sessie.loopt)
        assertEquals(100_000.0, opnieuw.beheer.stand.value.totaalMs.toDouble(), 300.0)
        wacht(500)
        assertEquals(100_000.0, opnieuw.beheer.stand.value.totaalMs.toDouble(), 300.0)
    }
}
