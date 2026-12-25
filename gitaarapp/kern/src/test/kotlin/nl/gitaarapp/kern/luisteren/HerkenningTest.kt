package nl.gitaarapp.kern.luisteren

import nl.gitaarapp.kern.geluid.SAMPLERATE
import nl.gitaarapp.kern.inhoud.Akkoorden
import nl.gitaarapp.kern.inhoud.Akkoordschema
import nl.gitaarapp.kern.inhoud.Patronen
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import kotlin.math.abs
import kotlin.random.Random

/**
 * De testset uit hoofdstuk 5: alle patronen en akkoordschema's op 60 en 90 bpm, met ruis en galm.
 * Draait altijd met de gesimuleerde snaar en met -Dgitaar.samples=map ook met echte opnames.
 */
class HerkenningTest {
    private val bronnen: Map<String, Klankbron> = buildMap {
        put("synth", SynthetischeBron)
        System.getProperty("gitaar.samples")?.let { put("echt", Opnamebron(File(it))) }
    }

    private val onterechtFout = setOf(Oordeel.VROEG, Oordeel.LAAT, Oordeel.ANDERE_NOOT, Oordeel.GEMIST)

    private fun List<Gespeeld>.deel(vararg o: Oordeel) = if (isEmpty()) 0.0 else 100.0 * count { it.oordeel.oordeel in o } / size

    private fun meld(naam: String, wat: String, lijst: List<Gespeeld>) = println(">> ${naam.padEnd(5)} ${wat.padEnd(24)} ${Testset.verdeling(lijst)}")

    private fun speelAlles(
        bron: Klankbron, ingreep: Ingreep = Ingreep.GOED, kans: Double = 0.0, tempos: List<Int> = listOf(60, 90),
        strengheid: Strengheid = Strengheid.NORMAAL, ruisDb: Double = -62.0, ontstemming: Int = 0, galm: Double = 0.15,
    ) = Testset.alles(bron, ingreep, kans, Testset.gevallen(tempos), strengheid, ruisDb, ZAAD, ontstemming, galm).flatMap { it.second }

    @Test
    fun `minstens 95 procent van de juiste noten goed en hoogstens 2 procent onterecht fout`() {
        for ((naam, bron) in bronnen) {
            val lijst = speelAlles(bron)
            meld(naam, "alles goed gespeeld", lijst)
            assertTrue(lijst.deel(Oordeel.GOED) >= 95.0)
            assertTrue(lijst.deel(*onterechtFout.toTypedArray()) <= 2.0)
        }
    }

    @Test
    fun `weggelaten en verkeerde noten glippen er zelden door`() {
        for ((naam, bron) in bronnen) for (ingreep in listOf(Ingreep.WEGGELATEN, Ingreep.VERKEERD)) {
            val alles = speelAlles(bron, ingreep, 0.15)
            val fout = alles.filter { it.ingreep == ingreep }
            val rest = alles.filter { it.ingreep == Ingreep.GOED }
            meld(naam, ingreep.name.lowercase(), fout)
            meld(naam, "  de rest, goed gespeeld", rest)
            assertTrue(fout.deel(Oordeel.GOED, Oordeel.VROEG, Oordeel.LAAT) <= 4.0)
            assertTrue(rest.deel(Oordeel.GOED) >= 95.0)
            assertTrue(rest.deel(*onterechtFout.toTypedArray()) <= 2.0)
        }
    }

    @Test
    fun `timingfouten van 20, 60 en 120 ms`() {
        for ((naam, bron) in bronnen) for ((ingreep, juist) in listOf(
            Ingreep.MS20 to setOf(Oordeel.GOED),
            Ingreep.MS60 to setOf(Oordeel.VROEG, Oordeel.LAAT),
            Ingreep.MS120 to setOf(Oordeel.GEMIST),
        )) {
            val lijst = speelAlles(bron, ingreep, 0.3).filter { it.ingreep == ingreep }
            meld(naam, ingreep.name.lowercase(), lijst)
            assertTrue(lijst.deel(*juist.toTypedArray()) >= 93.0)
            assertTrue(lijst.filter { it.oordeel.oordeel == Oordeel.VROEG }.all { it.verschuivingMs < 0 })
            assertTrue(lijst.filter { it.oordeel.oordeel == Oordeel.LAAT }.all { it.verschuivingMs > 0 })
            // De gemeten afwijking moet ook als getal kloppen: daar gaat het verbeterpunt over.
            val fouten = lijst.mapNotNull { g -> g.oordeel.afwijkingMs?.let { it - g.verschuivingMs } }.sorted()
            if (ingreep != Ingreep.MS120) {
                println(">> ${naam.padEnd(5)}   meetfout ms: mediaan %.1f, 5%% %.1f, 95%% %.1f".format(fouten[fouten.size / 2], fouten[fouten.size / 20], fouten[fouten.size * 19 / 20]))
                assertTrue(abs(fouten[fouten.size / 2]) <= 6.0)
            }
        }
    }

    @Test
    fun `strengheid verandert de grens`() {
        val gevallen = Testset.gevallen(listOf(60)).filter { it.nr % 4 == 0 }
        fun deel(ingreep: Ingreep, strengheid: Strengheid, vararg o: Oordeel) =
            Testset.alles(SynthetischeBron, ingreep, 0.5, gevallen, strengheid).flatMap { it.second }.filter { it.ingreep == ingreep }.deel(*o)
        assertTrue(deel(Ingreep.MS120, Strengheid.RUIM, Oordeel.VROEG, Oordeel.LAAT) >= 93.0)
        assertTrue(deel(Ingreep.MS60, Strengheid.STRENG, Oordeel.VROEG, Oordeel.LAAT) >= 93.0)
        assertTrue(deel(Ingreep.MS20, Strengheid.STRENG, Oordeel.GOED) >= 80.0)
    }

    @Test
    fun `ook bij ander tempo, ruis, galm en een ontstemde gitaar zelden onterecht fout`() {
        for ((naam, bron) in bronnen) {
            val proeven = mapOf(
                "tempo 48" to { speelAlles(bron, tempos = listOf(48)) },
                "tempo 120" to { speelAlles(bron, tempos = listOf(120)) },
                "tempo 160" to { speelAlles(bron, tempos = listOf(160)) },
                "ruis -45 dB" to { speelAlles(bron, tempos = listOf(75), ruisDb = -45.0) },
                "veel galm" to { speelAlles(bron, tempos = listOf(75), galm = 0.4) },
                "15 cent te laag" to { speelAlles(bron, tempos = listOf(75), ontstemming = -15) },
                "15 cent te hoog" to { speelAlles(bron, tempos = listOf(75), ontstemming = 15) },
            )
            for ((wat, proef) in proeven) {
                val lijst = proef()
                meld(naam, wat, lijst)
                assertTrue("$naam $wat", lijst.deel(*onterechtFout.toTypedArray()) <= 2.5)
                // Boven het schema (92 bpm) mag er meer onzeker zijn, maar niet meer fout.
                assertTrue("$naam $wat", lijst.deel(Oordeel.GOED) >= if (wat == "tempo 160") 80.0 else 90.0)
            }
        }
    }

    private fun luister(opname: FloatArray, akkoord: String, patroonNr: Int): List<NootOordeel> {
        val stappen = verwachteStappen(akkoord, patroonNr)
        val luisteraar = PatroonLuisteraar(SAMPLERATE, ruisvloerDb = -58.0)
        stappen.forEach(luisteraar::verwacht)
        return opname.toList().chunked(1_000).flatMap { luisteraar.voegToe(it.toFloatArray()) }
    }

    private fun verwachteStappen(akkoord: String, patroonNr: Int): List<VerwachteStap> {
        val plan = nl.gitaarapp.kern.maat.Speelplan(Patronen.van(patroonNr), Akkoorden.reeks(akkoord))
        val verwachting = Verwachting(plan)
        return (0 until 32).mapNotNull { k ->
            val frame = SAMPLERATE + k * 20_000L
            verwachting.stap(nl.gitaarapp.kern.maat.Achtste(k.toLong(), frame, 20_000.0, k / 8, k % 8, 72), frame)
        }
    }

    @Test
    fun `niet spelen is gemist en nooit goed`() {
        for (nr in listOf(1, 6, 8)) {
            val opname = Proefgitaar(SynthetischeBron, Random(nr), SAMPLERATE * 16).opname(-62.0)
            val uit = luister(opname, "Am", nr)
            assertEquals(verwachteStappen("Am", nr).sumOf { maxOf(1, it.noten.size) }, uit.size)
            assertTrue(uit.groupingBy { it.oordeel }.eachCount().toString(), uit.all { it.oordeel == Oordeel.GEMIST })
        }
    }

    @Test
    fun `een heel ander akkoord wordt niet goedgekeurd`() {
        var goed = 0
        var totaal = 0
        for ((verwacht, echt) in listOf("Am" to "G", "C" to "D", "E" to "F", "Em" to "A")) {
            val gitaar = Proefgitaar(SynthetischeBron, Random(1), SAMPLERATE * 16)
            val andere = verwachteStappen(echt, 6).associateBy { it.frame }
            for (stap in verwachteStappen(verwacht, 6)) for (noot in andere.getValue(stap.frame).noten) {
                gitaar.pluk(noot.snaar, noot.midi, stap.frame.toInt(), -10.0)
            }
            val gelijk = verwachteStappen(verwacht, 6).filter { s -> s.noten.map { it.midi } == andere.getValue(s.frame).noten.map { it.midi } }.map { it.maat to it.stap }.toSet()
            val uit = luister(gitaar.opname(-62.0), verwacht, 6).filter { (it.maat to it.stap) !in gelijk }
            totaal += uit.size
            goed += uit.count { it.oordeel == Oordeel.GOED }
        }
        println(">> heel ander akkoord: $goed van $totaal toch goed")
        assertTrue(goed <= 0.08 * totaal)
    }

    @Test
    fun `de blokgrootte van de microfoon maakt niet uit`() {
        val geval = Testset.Geval(Patronen.van(5), Akkoordschema.van("C G"), 90, 3)
        assertEquals(
            Testset.speel(geval, SynthetischeBron).map { it.oordeel },
            Testset.speel(geval, SynthetischeBron, blokgrootte = 1_733).map { it.oordeel },
        )
    }

    private companion object {
        /** Een ander zaad dan waarmee is afgesteld. */
        const val ZAAD = 5
    }
}
