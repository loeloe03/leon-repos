package nl.gitaarapp

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.v2.createAndroidComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.performClick
import androidx.lifecycle.Lifecycle
import androidx.test.ext.junit.runners.AndroidJUnit4
import nl.gitaarapp.audio.Motorfase
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.Rule
import org.junit.runner.RunWith
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** De hele app met de echte opslag en navigatie, alleen het geluid is nagebootst. */
@RunWith(AndroidJUnit4::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(qualifiers = "nl-w407dp-h904dp-xhdpi")
class AppTest {
    @get:Rule
    val compose = createAndroidComposeRule<MainActivity>()

    private val app get() = compose.activity.application as Proefapplicatie
    private val motor get() = app.onderdelen.motor.stand.value

    private fun wachtOp(tekst: String) = compose.waitUntil(10_000) { compose.onAllNodesWithText(tekst).fetchSemanticsNodes().isNotEmpty() }
    private fun tik(tekst: String) {
        wachtOp(tekst)
        compose.onAllNodes(hasText(tekst) and hasClickAction()).onFirst().performClick()
        compose.waitForIdle()
    }

    private fun menu(keuze: String) {
        compose.onNodeWithContentDescription("Menu").performClick()
        tik(keuze)
    }

    @Test
    fun `elk scherm gaat open en terug`() {
        for (tab in listOf("Patronen", "Hals", "Schema", "Logboek", "Vandaag")) {
            tik(tab)
            compose.onNodeWithContentDescription("Menu").assertIsDisplayed()
        }
        for ((keuze, herkenning) in listOf("Stemmen" to "Snaar", "Akkoordcheck" to "Dm", "Instellingen" to "Hoe precies moet je op de tel zitten?")) {
            menu(keuze)
            wachtOp(herkenning)
            compose.onNodeWithContentDescription("Terug").performClick()
            compose.waitForIdle()
        }
        menu("Instellingen")
        tik("Vertraging ijken")
        wachtOp("Begin")
        compose.onNodeWithContentDescription("Terug").performClick()
        tik("Testopnames")
        wachtOp("Begin met opnemen")
        assertFalse(app.geluid.speelt || app.geluid.neemtOp)
    }

    @Test
    fun `start speelt op patronen het patroon en elders de metronoom`() {
        tik("Start")
        assertEquals(Motorfase.SPEELT, motor.fase)
        assertEquals(null, motor.opdracht!!.patroon)
        assertTrue(compose.activity.window.decorView.keepScreenOnErgens())
        tik("Stop")
        assertFalse(app.geluid.speelt)
        tik("Patronen")
        compose.onNodeWithContentDescription("Tempo 2 omhoog").performClick()
        val bpm = motor.bpm
        tik("Start")
        assertEquals(1, motor.opdracht!!.patroon!!.nr)
        assertEquals(62, bpm)
        app.geluid.draai(9.0) { compose.waitForIdle() }
        assertTrue(app.onderdelen.motor.positie()!!.maat >= 0)
        // Uit beeld: alles stil.
        compose.activityRule.scenario.moveToState(Lifecycle.State.CREATED)
        assertFalse(app.geluid.speelt)
        compose.activityRule.scenario.moveToState(Lifecycle.State.RESUMED)
        wachtOp("Start")
    }

    @Test
    fun `microfoon gaat pas aan bij stemmen en weer uit bij weggaan`() {
        assertFalse(app.geluid.neemtOp)
        menu("Stemmen")
        compose.waitUntil(5_000) { app.geluid.neemtOp }
        compose.onNodeWithContentDescription("Terug").performClick()
        compose.waitUntil(5_000) { !app.geluid.neemtOp }
    }

    private fun android.view.View.keepScreenOnErgens(): Boolean =
        keepScreenOn || (this as? android.view.ViewGroup)?.let { g -> (0 until g.childCount).any { g.getChildAt(it).keepScreenOnErgens() } } == true
}
