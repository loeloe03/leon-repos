package nl.gitaarapp

import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.flow.filterNotNull
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.job
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import nl.gitaarapp.kern.luisteren.Strengheid
import nl.gitaarapp.kern.luisteren.Testopname
import nl.gitaarapp.kern.luisteren.Wav
import nl.gitaarapp.kern.regels.Gevoel
import nl.gitaarapp.kern.regels.LogboekFout
import nl.gitaarapp.kern.regels.Sessie
import nl.gitaarapp.opslag.Bewaarplaats
import nl.gitaarapp.opslag.Logboekdatabase
import nl.gitaarapp.opslag.Testopnames
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.io.ByteArrayOutputStream
import java.io.File

@RunWith(AndroidJUnit4::class)
class OpslagTest {
    private val context = ApplicationProvider.getApplicationContext<Context>()

    private val sessie = Sessie(
        tijdMs = 1_760_000_000_000, week = 3, patroon = 3, bpm = 58, minuten = 19, gevoel = Gevoel.GING_GOED, notitie = "Duim liep \"vanzelf\" door",
        percentageGoed = 88.5, afwijkingMs = -12.0, spreidingMs = 21.0, zwaksteStap = 5, zwaksteAkkoord = "C",
    )

    /** Opent alles opnieuw, zoals na afsluiten of een update van de app. */
    private fun <T> geopend(werk: suspend (Bewaarplaats) -> T): T = runBlocking {
        val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
        val database = Logboekdatabase.open(context)
        try {
            withTimeout(20_000) { werk(Bewaarplaats.open(context, database, scope)) }
        } finally {
            scope.coroutineContext.job.cancelAndJoin()
            database.close()
        }
    }

    @Test
    fun `sessies en voorkeuren blijven bewaard na afsluiten`() {
        geopend {
            it.bewaar(sessie)
            it.wijzig { v -> v.copy(week = 3, tempos = mapOf(3 to 61), strengheid = Strengheid.STRENG) }
        }
        geopend {
            assertEquals(listOf(sessie), it.sessies.filterNotNull().first().map { s -> s.copy(id = 0) })
            val v = it.voorkeuren.filterNotNull().first()
            assertEquals(3, v.week)
            assertEquals(61, v.tempos[3])
            assertEquals(Strengheid.STRENG, v.strengheid)
        }
    }

    @Test
    fun `exporteren, opnieuw installeren en importeren geeft alles terug`() {
        val tekst = geopend {
            it.bewaar(sessie)
            it.bewaar(sessie.copy(tijdMs = sessie.tijdMs + 86_400_000, notitie = ""))
            it.wijzig { v -> v.copy(week = 3, tempos = mapOf(3 to 61)) }
            it.exporteer()
        }
        context.deleteDatabase(Logboekdatabase.NAAM)
        File(context.filesDir, "datastore").deleteRecursively()
        geopend {
            assertEquals(2, it.importeer(tekst))
            assertEquals("dubbel importeren voegt niets toe", 0, it.importeer(tekst))
            val v = it.wijzig { v -> v }
            assertEquals(3, v.week)
            assertEquals(61, v.tempos[3])
            it.wijzig { v -> v.copy(week = 7) }
            it.importeer(tekst)
            assertEquals("een gevuld logboek houdt zijn eigen week", 7, it.wijzig { v -> v }.week)
        }
        geopend { b -> assertThrows(LogboekFout::class.java) { runBlocking { b.importeer("geen json") } } }
    }

    @Test
    fun `een beschadigd voorkeurenbestand laat het logboek met rust`() {
        geopend { it.bewaar(sessie); it.wijzig { v -> v.copy(week = 5) } }
        File(context.filesDir, "datastore/voorkeuren.json").writeText("{kapot")
        geopend {
            assertEquals(1, it.voorkeuren.filterNotNull().first().week)
            assertEquals(1, it.sessies.filterNotNull().first().size)
        }
    }

    @Test
    fun `testopnames krijgen een volgnummer en zijn te exporteren`() {
        val opnames = Testopnames(File(context.cacheDir, "proef"))
        val samples = FloatArray(48_000) { if (it % 100 < 50) 0.25f else -0.25f }
        val label = Testopname.Vrij("Lage E")
        opnames.bewaar(label, samples, 48_000)
        opnames.bewaar(label, samples, 48_000)
        val alle = opnames.alle()
        assertEquals(setOf("vrij_lage-e.wav", "vrij_lage-e-2.wav"), alle.map { it.bestand.name }.toSet())
        assertEquals(1.0, alle.first().seconden, 0.001)
        val uit = ByteArrayOutputStream()
        opnames.exporteer(alle.first(), uit)
        assertArrayEquals(samples, Wav.lees(uit.toByteArray()).samples, 1e-4f)
        alle.forEach(opnames::verwijder)
        assertTrue(opnames.alle().isEmpty())
    }
}
