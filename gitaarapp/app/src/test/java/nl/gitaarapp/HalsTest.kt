package nl.gitaarapp

import android.os.Looper
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.runBlocking
import nl.gitaarapp.kern.geluid.SAMPLERATE
import nl.gitaarapp.kern.geluid.Snaarsynthese
import nl.gitaarapp.kern.hals.Drieklank
import nl.gitaarapp.kern.hals.Drieklankvormen
import nl.gitaarapp.kern.hals.Snarengroep
import nl.gitaarapp.ui.schermen.AkkoordcheckModel
import nl.gitaarapp.ui.schermen.HalsModel
import nl.gitaarapp.ui.schermen.Halsmodus
import nl.gitaarapp.ui.schermen.IjkModel
import nl.gitaarapp.ui.schermen.Quizscore
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Shadows.shadowOf
import java.time.Duration
import kotlin.random.Random

/** De speelquiz en kijkquiz met nagebootste microfoon. */
@RunWith(AndroidJUnit4::class)
class HalsTest {
    private val app = ApplicationProvider.getApplicationContext<Proefapplicatie>()
    private val geluid = app.geluid
    private val toeval = Random(7)
    private val stil: (Long) -> Float = { toeval.nextFloat() * 0.0004f }

    private fun wachtTot(voorwaarde: () -> Boolean) {
        repeat(400) {
            shadowOf(Looper.getMainLooper()).idleFor(Duration.ofMillis(10))
            if (voorwaarde()) return
            Thread.sleep(5)
        }
        throw AssertionError("te lang gewacht")
    }

    private fun draai(seconden: Double) = geluid.draai(seconden) { shadowOf(Looper.getMainLooper()).idle() }

    /** Slaat [noten] tegelijk aan en laat ze [seconden] klinken; daarna gedempt. */
    private fun speel(noten: List<Int>, seconden: Double = 1.4) {
        val begin = geluid.nu + SAMPLERATE / 20
        val klank = noten.map { Snaarsynthese.noot(it) }
        val lengte = (seconden * SAMPLERATE).toInt()
        geluid.microfoon = { frame ->
            val i = (frame - begin).toInt()
            val demp = ((lengte - i) / 2_000f).coerceIn(0f, 1f)
            stil(frame) + if (i in 0 until lengte) klank.sumOf { it.getOrElse(i) { 0f }.toDouble() }.toFloat() * 0.25f * demp else 0f
        }
        draai(seconden + 0.1)
    }

    private fun model(): HalsModel {
        wachtTot { app.onderdelen.bewaarplaats.voorkeuren.value != null }
        return HalsModel(app.onderdelen)
    }

    @Test
    fun `speelquiz keurt goed, telt een andere drieklank als mis en gaat vanzelf verder`() {
        val model = model()
        assertEquals(Drieklank.van("Am"), model.stand.value.drieklank)
        assertEquals(listOf("2-1-0", "5-5-5", "9-10-8"), model.stand.value.vormen.map { it.fretnaam })
        model.kiesModus(Halsmodus.SPEELQUIZ)
        assertFalse(geluid.neemtOp)
        geluid.microfoon = stil
        model.beginSpeelquiz()
        draai(2.2)
        app.onderdelen.luisterpost.slaIjkingOver()
        shadowOf(Looper.getMainLooper()).idle()

        val eerste = model.stand.value.speelvraag!!.drieklank
        speel(Drieklankvormen.van(eerste, Snarengroep.HOOG)[1].noten)
        val na = model.stand.value
        assertTrue("${na.speelvraag}", na.speelvraag!!.uitslag!!.goed)
        assertEquals(Quizscore(1, 1), na.score)
        geluid.microfoon = stil
        draai(1.8)
        val tweede = model.stand.value.speelvraag!!
        assertNull("nieuwe vraag zonder uitslag", tweede.uitslag)

        // Een halve toon te hoog: zeker mis, en daarna goed telt niet meer als goed.
        speel(Drieklankvormen.van(tweede.drieklank, Snarengroep.HOOG)[1].noten.map { it + 1 })
        assertTrue("${model.stand.value.speelvraag}", model.stand.value.speelvraag!!.mis)
        assertEquals(tweede.drieklank, model.stand.value.speelvraag!!.drieklank)
        geluid.microfoon = stil
        draai(0.8)
        speel(Drieklankvormen.van(tweede.drieklank, Snarengroep.HOOG)[1].noten)
        assertEquals(Quizscore(1, 2), model.stand.value.score)
        wachtTot { app.onderdelen.bewaarplaats.nu.quizfouten.containsKey(tweede.drieklank.naam) }

        model.kiesModus(Halsmodus.LEREN)
        assertFalse(geluid.neemtOp)
        assertNull(model.stand.value.speelvraag)
    }

    @Test
    fun `kijkquiz geeft vier antwoorden en onthoudt fouten`() {
        val model = model()
        model.kiesModus(Halsmodus.KIJKQUIZ)
        val vraag = model.stand.value.kijkvraag!!.vraag
        assertEquals(4, vraag.antwoorden.toSet().size)
        val fout = vraag.antwoorden.first { it != vraag.goedeAntwoord }
        model.antwoord(fout)
        model.antwoord(vraag.goedeAntwoord)
        assertEquals("een tweede antwoord telt niet", fout, model.stand.value.kijkvraag!!.antwoord)
        assertEquals(Quizscore(0, 1), model.stand.value.score)
        wachtTot { app.onderdelen.bewaarplaats.nu.quizfouten == mapOf(vraag.goedeAntwoord to 1) }
        wachtTot { geluid.speelt }
        model.volgendeKijkvraag()
        assertNotNull(model.stand.value.kijkvraag)
        assertNull(model.stand.value.kijkvraag!!.antwoord)
    }

    @Test
    fun `een scherm verlaten laat het patroon doorluisteren`() {
        val model = model()
        val check = AkkoordcheckModel(app.onderdelen)
        val ijk = IjkModel(app.onderdelen)
        geluid.microfoon = stil
        runBlocking { app.onderdelen.bewaarplaats.wijzig { it.copy(luisteren = true) } }
        wachtTot { app.onderdelen.bewaarplaats.nu.luisteren }
        app.onderdelen.regie.startPatroon()
        wachtTot { geluid.neemtOp }
        assertTrue(app.onderdelen.luisterpost.luistert.value)
        // Zo gaat het bij openen en verlaten van deze schermen terwijl er een patroon speelt.
        check.breekAf()
        ijk.breekAf()
        model.stopSpeelquiz()
        assertTrue("het patroon hoort nog", geluid.neemtOp)

        // Een check beginnen neemt de microfoon over en zet het patroon stil; afbreken doet hem dicht.
        check.beginSnaren()
        assertFalse(app.onderdelen.motor.stand.value.bezig)
        assertTrue(geluid.neemtOp)
        check.breekAf()
        assertFalse(geluid.neemtOp)
        assertFalse(app.onderdelen.luisterpost.luistert.value)
    }
}
