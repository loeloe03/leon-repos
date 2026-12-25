package nl.gitaarapp

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.State
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.hasScrollToIndexAction
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performScrollToIndex
import androidx.compose.ui.unit.Density
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.github.takahirom.roborazzi.captureRoboImage
import nl.gitaarapp.audio.Eindrapport
import nl.gitaarapp.audio.Luisterwijze
import nl.gitaarapp.audio.Motorfase
import nl.gitaarapp.audio.Motorstand
import nl.gitaarapp.audio.Nootplek
import nl.gitaarapp.audio.Speelopdracht
import nl.gitaarapp.audio.Speelpositie
import nl.gitaarapp.audio.Uitgang
import nl.gitaarapp.kern.hals.Drieklank
import nl.gitaarapp.kern.hals.Drieklankvormen
import nl.gitaarapp.kern.hals.Quizvraag
import nl.gitaarapp.kern.hals.Snarengroep
import nl.gitaarapp.kern.inhoud.Akkoorden
import nl.gitaarapp.kern.inhoud.Patronen
import nl.gitaarapp.kern.inhoud.Vinger
import nl.gitaarapp.kern.inhoud.Weken
import nl.gitaarapp.kern.luisteren.Drieklankuitslag
import nl.gitaarapp.kern.luisteren.IjkFase
import nl.gitaarapp.kern.luisteren.Klankoordeel
import nl.gitaarapp.kern.luisteren.Klinkt
import nl.gitaarapp.kern.luisteren.NootOordeel
import nl.gitaarapp.kern.luisteren.Oordeel
import nl.gitaarapp.kern.luisteren.Ronde
import nl.gitaarapp.kern.luisteren.Stemstand
import nl.gitaarapp.kern.luisteren.Strengheid
import nl.gitaarapp.kern.regels.Bloksoort
import nl.gitaarapp.kern.regels.Dagsessie
import nl.gitaarapp.kern.regels.Gevoel
import nl.gitaarapp.kern.regels.Oefenstukje
import nl.gitaarapp.kern.regels.Rapport
import nl.gitaarapp.kern.regels.Sessie
import nl.gitaarapp.kern.regels.Telling
import nl.gitaarapp.kern.regels.Verbeterpunt
import nl.gitaarapp.kern.regels.Voorkeuren
import nl.gitaarapp.oefenen.Dagstand
import nl.gitaarapp.oefenen.Oefenkeuze
import nl.gitaarapp.oefenen.Opgeslagen
import nl.gitaarapp.ui.Kader
import nl.gitaarapp.ui.Tab
import nl.gitaarapp.ui.schermen.AkkoordcheckInhoud
import nl.gitaarapp.ui.schermen.Checkstand
import nl.gitaarapp.ui.schermen.Checkstap
import nl.gitaarapp.ui.schermen.HalsInhoud
import nl.gitaarapp.ui.schermen.Halsmodus
import nl.gitaarapp.ui.schermen.Halsstand
import nl.gitaarapp.ui.schermen.IjkInhoud
import nl.gitaarapp.ui.schermen.Ijkstand
import nl.gitaarapp.ui.schermen.InstellingenInhoud
import nl.gitaarapp.ui.schermen.Kijkvraag
import nl.gitaarapp.ui.schermen.LogboekInhoud
import nl.gitaarapp.ui.schermen.MuziekInhoud
import nl.gitaarapp.ui.schermen.Opnamestand
import nl.gitaarapp.ui.schermen.PatronenInhoud
import nl.gitaarapp.ui.schermen.Quizscore
import nl.gitaarapp.ui.schermen.SchemaInhoud
import nl.gitaarapp.ui.schermen.Speelvraag
import nl.gitaarapp.ui.schermen.StemInhoud
import nl.gitaarapp.ui.schermen.TestopnameInhoud
import nl.gitaarapp.ui.schermen.VandaagInhoud
import nl.gitaarapp.ui.schermen.Vandaagstand
import nl.gitaarapp.ui.schermen.Wisselstand
import nl.gitaarapp.ui.schermen.WisselsInhoud
import nl.gitaarapp.ui.thema.GitaarThema
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.time.LocalDate
import java.time.ZoneId

/** Tekent elk scherm op telefoonmaat. De beelden komen in `app/build/schermen`. */
@RunWith(AndroidJUnit4::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(qualifiers = "nl-w407dp-h904dp-xhdpi")
class SchermTest {
    @get:Rule
    val compose = createComposeRule()

    private fun <T> vast(waarde: T): State<T> = object : State<T> { override val value = waarde }

    private fun beeld(
        naam: String, donker: Boolean = false, tab: Tab? = null, motor: Motorstand = Motorstand(bpm = 66), dag: Dagstand = Dagstand(),
        letters: Float = 1f, inhoud: @Composable () -> Unit,
    ) {
        compose.setContent {
            CompositionLocalProvider(LocalDensity provides Density(LocalDensity.current.density, letters)) {
                GitaarThema(donker) { Kader(tab, motor, dag, inhoud = inhoud) }
            }
        }
        compose.onRoot().captureRoboImage("build/schermen/$naam.png")
        keurBedienbaar(naam)
    }

    /** Alles wat je kunt aantikken heeft een naam voor TalkBack en is minstens 48 dp hoog en breed. */
    private fun keurBedienbaar(naam: String) {
        for (knoop in compose.onAllNodes(hasClickAction()).fetchSemanticsNodes()) {
            val config = knoop.config
            val label = config.getOrNull(SemanticsProperties.Text).orEmpty().joinToString { it.text } +
                config.getOrNull(SemanticsProperties.ContentDescription).orEmpty().joinToString()
            assertTrue("$naam: aantikbaar zonder naam op ${knoop.boundsInRoot}", label.isNotBlank())
            val vak = knoop.touchBoundsInRoot
            val minimaal = 47.5f * knoop.layoutInfo.density.density
            // Half achter de balk gescholde knoppen zijn afgekapt; die tellen niet.
            if (knoop.boundsInRoot.height >= knoop.size.height - 1) {
                assertTrue("$naam: '$label' is ${vak.width} x ${vak.height}, minimaal $minimaal", vak.width >= minimaal && vak.height >= minimaal)
            }
        }
    }

    @Test
    fun `patronen met grote letters`() = beeld("groot-patronen", tab = Tab.PATRONEN, motor = luisterend, letters = 1.5f) {
        PatronenInhoud(
            keuze, luisterend, vast(Speelpositie(1, 6, 0.4, Akkoorden.van("G"))), oordelen(),
            Ronde(1, 66, rapport, punt, 68), null, null, null, Voorkeuren(luisteren = true), Uitgang.LUIDSPREKER, magLuisteren = true,
        )
    }

    @Test
    fun `vandaag met grote letters`() {
        val dag = Dagstand(Dagsessie(actief = Bloksoort.PATROON), resterendMs = 312_000, minuten = 7, week = week)
        beeld("groot-vandaag", tab = Tab.VANDAAG, motor = Motorstand(bpm = 120), dag = dag, letters = 1.5f) { VandaagInhoud(Vandaagstand(week, 62, dag = dag), vandaagDatum) }
    }

    @Test
    fun `hals met grote letters`() = beeld("groot-hals", tab = Tab.HALS, letters = 1.5f) { HalsInhoud(Halsstand(gekozen = am[1])) }

    @Test
    fun `stemmen met grote letters`() = beeld("groot-stemmen", letters = 1.5f) { StemInhoud(Stemstand(5, -18.4, 108.8), vastOp = null) }

    private val week = Weken.van(3)
    private val keuze = Oefenkeuze.van(week)
    private val luisterend = Motorstand(
        Motorfase.SPEELT, 66, Speelopdracht(week.patroon, week.schema.akkoorden, luisterwijze = Luisterwijze(Strengheid.NORMAAL, true, 0.0)),
    )
    private val punt = Verbeterpunt(
        "Je middelvinger-noot op 3-en komt gemiddeld 60 ms te laat. Speel vier maten op 56 bpm.", Oefenstukje("G", 5, 56),
    )
    private val rapport = Rapport(212, 184, 9, 86.8, 18.0, 27.0, 5, "G")

    private fun oordelen(): Map<Nootplek, NootOordeel> {
        val rij = listOf(Oordeel.GOED, Oordeel.VROEG, Oordeel.LAAT, Oordeel.GOED, Oordeel.ANDERE_NOOT, Oordeel.GEMIST, Oordeel.ONZEKER)
        return week.patroon.stappen.take(7).associate { stap ->
            val vinger = stap.plukken.first().vinger
            Nootplek(stap.index, vinger) to NootOordeel(0, stap.index, "G", vinger, 50, rij[stap.index])
        }
    }

    @Test
    fun `patronen stil`() = beeld("patronen-stil", tab = Tab.PATRONEN) {
        PatronenInhoud(keuze, Motorstand(bpm = 66), vast(null), emptyMap(), null, null, null, null, Voorkeuren(), Uitgang.LUIDSPREKER, magLuisteren = true)
    }

    @Test
    fun `patronen luistert`() = beeld("patronen-luistert", tab = Tab.PATRONEN, motor = luisterend) {
        PatronenInhoud(
            keuze, luisterend, vast(Speelpositie(1, 6, 0.4, Akkoorden.van("G"))), oordelen(),
            Ronde(1, 66, rapport, punt, 68), null, null, null, Voorkeuren(luisteren = true), Uitgang("usb", "USB-C-koptelefoon", true), magLuisteren = true,
        )
    }

    @Test
    fun `patronen donker met blok`() {
        val dag = Dagstand(Dagsessie(actief = Bloksoort.PATROON, gestartOpMs = 1), resterendMs = 312_000, minuten = 7)
        val motor = Motorstand(Motorfase.SPEELT, 72, Speelopdracht(Patronen.van(5), Akkoorden.reeks("C G Am Em")))
        beeld("patronen-donker", donker = true, tab = Tab.PATRONEN, motor = motor, dag = dag) {
            PatronenInhoud(
                Oefenkeuze.van(Weken.van(5)), motor, vast(Speelpositie(6, 1, 0.5, Akkoorden.van("Am"))), emptyMap(),
                null, null, null, null, Voorkeuren(), Uitgang.LUIDSPREKER, magLuisteren = false,
            )
        }
    }

    @Test
    fun `patronen rapport met klauw`() = beeld("patronen-rapport", tab = Tab.PATRONEN) {
        PatronenInhoud(
            Oefenkeuze.van(Weken.van(9)), Motorstand(bpm = 66), vast(null), emptyMap(), null, Eindrapport(rapport, punt, 66),
            null, null, Voorkeuren(luisteren = true), Uitgang.LUIDSPREKER, magLuisteren = true,
        )
    }

    @Test
    fun `patronen ijking`() = beeld("patronen-ijking", donker = true, tab = Tab.PATRONEN, motor = luisterend.copy(fase = Motorfase.IJKEN)) {
        PatronenInhoud(
            keuze, luisterend.copy(fase = Motorfase.IJKEN), vast(null), emptyMap(), null, null, null, IjkFase.NOOT,
            Voorkeuren(luisteren = true), Uitgang.LUIDSPREKER, magLuisteren = true,
        )
    }

    @Test
    fun stemmen() = beeld("stemmen") { StemInhoud(Stemstand(5, -18.4, 108.8), vastOp = null) }

    @Test
    fun `stemmen goed donker`() = beeld("stemmen-goed-donker", donker = true) { StemInhoud(Stemstand(3, 2.1, 196.2), vastOp = 3) }

    @Test
    fun akkoordcheck() = beeld("akkoordcheck") {
        AkkoordcheckInhoud(
            Checkstand(
                Akkoorden.van("C"), Checkstap.SNAREN_GEDAAN,
                mapOf(5 to Klankoordeel(48, Klinkt.GOED), 4 to Klankoordeel(52, Klinkt.GOED), 3 to Klankoordeel(55, Klinkt.DOF), 2 to Klankoordeel(60, Klinkt.ANDERE_NOOT, "B"), 1 to Klankoordeel(64, Klinkt.ONZEKER)),
            ),
        )
    }

    @Test
    fun `akkoordcheck bezig donker`() = beeld("akkoordcheck-bezig", donker = true) {
        AkkoordcheckInhoud(Checkstand(Akkoorden.van("D"), Checkstap.SNAREN, mapOf(4 to Klankoordeel(50, Klinkt.GOED))))
    }

    @Test
    fun wissels() = beeld("wissels", motor = Motorstand(Motorfase.SPEELT, 60)) {
        WisselsInhoud(Wisselstand(Akkoorden.van("G"), Akkoorden.van("C"), telt = true, schoon = 14, resterendMs = 23_000), true, vast(Speelpositie(1, 2, 0.1, Akkoorden.van("C"))))
    }

    @Test
    fun ijken() = beeld("ijken") { IjkInhoud(Ijkstand.Gelukt(43.0), Uitgang("bluetooth x", "Bluetooth (Buds)", true, true), 43.0) }

    @Test
    fun instellingen() = beeld("instellingen", donker = true) { InstellingenInhoud(Voorkeuren(), null, "0.1") }

    @Test
    fun testopnames() = beeld("testopnames") { TestopnameInhoud(Opnamestand(), emptyList(), keuze, 66, vast(null)) }

    private val vandaagDatum = LocalDate.of(2026, 12, 25)
    private val zone = ZoneId.of("Europe/Amsterdam")

    /** Drie weken oefenen met patroon 1, 2 en 3, op wisselende dagen. */
    private val logboek: List<Sessie> = listOf(
        // dagen geleden, week, bpm, minuten, goed, afwijking, spreiding
        listOf(20, 1, 60, 20, 71, 22, 41), listOf(19, 1, 63, 18, 78, 18, 36), listOf(17, 1, 66, 20, 74, 25, 38), listOf(13, 2, 60, 12, 82, 8, 30),
        listOf(12, 2, 63, 20, 88, -4, 25), listOf(10, 2, 66, 21, 90, -12, 22), listOf(8, 3, 56, 20, 69, 31, 44), listOf(6, 3, 56, 24, 77, 24, 35),
        listOf(5, 3, 59, 8, 75, 19, 37), listOf(3, 3, 59, 20, 84, 15, 29), listOf(1, 3, 62, 19, 88, 9, 24), listOf(0, 3, 65, 16, 91, 6, 21),
    ).mapIndexed { i, (dagen, week, bpm, minuten, goed, af, spreiding) ->
        Sessie(
            id = i + 1L, tijdMs = vandaagDatum.minusDays(dagen.toLong()).atTime(19, 30).atZone(zone).toInstant().toEpochMilli(),
            week = week, patroon = week, bpm = bpm, minuten = minuten, gevoel = Gevoel.entries[i % 3], notitie = if (i == 11) "Duim liep vanzelf door" else "",
            percentageGoed = goed.toDouble(), afwijkingMs = af.toDouble(), spreidingMs = spreiding.toDouble(), zwaksteStap = 5, zwaksteAkkoord = "G",
        )
    }.reversed()

    private operator fun <T> List<T>.component6() = this[5]
    private operator fun <T> List<T>.component7() = this[6]

    @Test
    fun vandaag() = beeld("vandaag", tab = Tab.VANDAAG, motor = Motorstand(bpm = 62)) { VandaagInhoud(Vandaagstand(week, 62), vandaagDatum) }

    @Test
    fun `vandaag halverwege donker`() {
        val dag = Dagstand(
            Dagsessie(mapOf(Bloksoort.WISSELS to 240_000L, Bloksoort.PATROON to 480_000L), setOf(Bloksoort.WISSELS, Bloksoort.PATROON)),
            minuten = 12, totaalMs = 720_000, begonnenOpMs = vandaagDatum.atTime(19, 0).atZone(ZoneId.systemDefault()).toInstant().toEpochMilli(),
            week = week, telling = Telling(mapOf(0 to Telling.Groep(100, 87))), afgelopen = Bloksoort.PATROON,
        )
        beeld("vandaag-halverwege", donker = true, tab = Tab.VANDAAG, dag = dag) { VandaagInhoud(Vandaagstand(week, 62, dag = dag), vandaagDatum) }
    }

    @Test
    fun `vandaag met voorstel`() = beeld("vandaag-voorstel", tab = Tab.VANDAAG, motor = Motorstand(bpm = 80)) {
        VandaagInhoud(Vandaagstand(week, 80, 4, Weken.van(4), opgeslagen = Opgeslagen(week, 77, 80, 91.0)), vandaagDatum)
    }

    @Test
    fun `opslaankaart in beeld`() {
        val dag = Dagstand(
            Dagsessie(klaar = Bloksoort.entries.toSet()), minuten = 19, totaalMs = 1_140_000, week = week,
            begonnenOpMs = vandaagDatum.minusDays(2).atTime(19, 0).atZone(ZoneId.systemDefault()).toInstant().toEpochMilli(),
        )
        compose.setContent { GitaarThema(false) { Kader(Tab.VANDAAG, Motorstand(bpm = 62), dag) { VandaagInhoud(Vandaagstand(week, 62, dag = dag), vandaagDatum) } } }
        compose.onNodeWithText("Weggooien").performScrollTo()
        compose.onRoot().captureRoboImage("build/schermen/vandaag-opslaan.png")
    }

    @Test
    fun schema() = beeld("schema", tab = Tab.SCHEMA) { SchemaInhoud(Voorkeuren(week = 3, tempos = mapOf(1 to 84, 2 to 81, 3 to 62)), beginOpen = 4) }

    @Test
    fun logboek() = beeld("logboek", tab = Tab.LOGBOEK) { LogboekInhoud(logboek, vandaagDatum, zone) }

    @Test
    fun `logboek onderaan donker`() {
        compose.setContent { GitaarThema(true) { Kader(Tab.LOGBOEK, Motorstand(bpm = 62), Dagstand()) { LogboekInhoud(logboek, vandaagDatum, zone) } } }
        compose.onNode(hasScrollToIndexAction()).performScrollToIndex(4)
        compose.onRoot().captureRoboImage("build/schermen/logboek-onder.png")
    }

    @Test
    fun `logboek leeg`() = beeld("logboek-leeg", tab = Tab.LOGBOEK) { LogboekInhoud(emptyList(), vandaagDatum, zone) }

    @Test
    fun muziek() = beeld("muziek") { MuziekInhoud(week) }

    private val am = Drieklankvormen.van(Drieklank.van("Am"), Snarengroep.HOOG)

    @Test
    fun hals() = beeld("hals", tab = Tab.HALS) { HalsInhoud(Halsstand(gekozen = am[1])) }

    @Test
    fun `hals in het blok drieklanken`() {
        val dag = Dagstand(Dagsessie(actief = Bloksoort.DRIEKLANKEN, gestartOpMs = 1), resterendMs = 200_000, minuten = 12)
        beeld("hals-blok", donker = true, tab = Tab.HALS, dag = dag) { HalsInhoud(Halsstand(Drieklank.van("F"), Snarengroep.MIDDEN), taak = Weken.van(7).drieklankTaak) }
    }

    @Test
    fun speelquiz() = beeld("speelquiz", tab = Tab.HALS) {
        val uit = Drieklankuitslag(am[1], listOf(Klankoordeel(60, Klinkt.GOED), Klankoordeel(64, Klinkt.DOF), Klankoordeel(69, Klinkt.ANDERE_NOOT, "A#")))
        HalsInhoud(Halsstand(modus = Halsmodus.SPEELQUIZ, speelvraag = Speelvraag(Drieklank.van("Am"), uit, mis = true), score = Quizscore(3, 5)))
    }

    @Test
    fun `speelquiz goed donker`() = beeld("speelquiz-goed", donker = true, tab = Tab.HALS) {
        val uit = Drieklankuitslag(am[1], am[1].noten.map { Klankoordeel(it, Klinkt.GOED) })
        HalsInhoud(Halsstand(modus = Halsmodus.SPEELQUIZ, speelvraag = Speelvraag(Drieklank.van("Am"), uit), score = Quizscore(4, 5)))
    }

    @Test
    fun `kijkquiz vraag`() = beeld("kijkquiz", tab = Tab.HALS) {
        HalsInhoud(Halsstand(modus = Halsmodus.KIJKQUIZ, kijkvraag = Kijkvraag(Quizvraag(am[2], listOf("F#", "Am", "A", "Dm")))))
    }

    @Test
    fun `kijkquiz fout donker`() = beeld("kijkquiz-fout", donker = true, tab = Tab.HALS) {
        HalsInhoud(Halsstand(modus = Halsmodus.KIJKQUIZ, kijkvraag = Kijkvraag(Quizvraag(am[2], listOf("F#", "Am", "A", "Dm")), "A"), score = Quizscore(6, 8)))
    }
}
