package nl.gitaarapp.kern.luisteren

import nl.gitaarapp.kern.geluid.SAMPLERATE
import nl.gitaarapp.kern.inhoud.Akkoordschema
import nl.gitaarapp.kern.inhoud.Patroon
import nl.gitaarapp.kern.inhoud.Patronen
import nl.gitaarapp.kern.inhoud.Akkoordschemas
import nl.gitaarapp.kern.maat.Achtste
import nl.gitaarapp.kern.maat.Speelplan
import kotlin.math.roundToInt
import kotlin.math.roundToLong
import kotlin.random.Random

/** Wat er in de proef met een noot gebeurde. */
enum class Ingreep { GOED, WEGGELATEN, VERKEERD, MS20, MS60, MS120 }

class Gespeeld(val ingreep: Ingreep, val verschuivingMs: Double, val oordeel: NootOordeel, val noten: Int)

object Testset {
    data class Geval(val patroon: Patroon, val schema: Akkoordschema, val bpm: Int, val nr: Int)

    fun gevallen(tempos: List<Int> = listOf(60, 90)): List<Geval> {
        var nr = 0
        return tempos.flatMap { bpm -> Patronen.alle.flatMap { p -> Akkoordschemas.alle.map { Geval(p, it, bpm, nr++) } } }
    }

    /**
     * Speelt één geval en luistert mee. [kans] is de kans per stap op [ingreep]; de overige
     * noten worden goed gespeeld, met een menselijke spreiding van enkele milliseconden.
     */
    fun speel(
        geval: Geval, bron: Klankbron, ingreep: Ingreep = Ingreep.GOED, kans: Double = 0.0,
        strengheid: Strengheid = Strengheid.NORMAAL, ruisDb: Double = -62.0, zaad: Int = 1,
        ontstemming: Int = 0, galm: Double = 0.15, blokgrootte: Int = 480,
    ): List<Gespeeld> {
        val toeval = Random(geval.nr * 7919 + ingreep.ordinal * 101 + zaad * 1_000_003)
        val plan = Speelplan(geval.patroon, geval.schema.akkoorden)
        val maten = maxOf(4, geval.schema.akkoorden.size)
        val achtste = SAMPLERATE * 30.0 / geval.bpm
        val aanloop = SAMPLERATE
        val gitaar = Proefgitaar(Ontstemd.van(bron, ontstemming), toeval, (aanloop + maten * 8 * achtste + SAMPLERATE).toInt())
        val verwachting = Verwachting(plan)
        val stappen = mutableListOf<VerwachteStap>()
        val gedaan = mutableMapOf<Triple<Int, Int, Int>, Pair<Ingreep, Double>>()
        var vorigAkkoord = plan.akkoord(0)!!
        for (maat in 0 until maten) {
            val akkoord = plan.akkoord(maat)!!
            for (index in 0 until 8) {
                val volgnummer = maat * 8L + index
                val frame = aanloop + (volgnummer * achtste).roundToLong()
                if (index == 0 && akkoord != vorigAkkoord) {
                    // Greep wisselen: snaren met een andere fret vallen vlak voor de maat stil.
                    for (snaar in 1..6) {
                        if (akkoord.fret(snaar) != vorigAkkoord.fret(snaar)) {
                            gitaar.dempSnaar(snaar, frame.toInt() - toeval.nextInt(1_000, 5_000))
                        }
                    }
                    vorigAkkoord = akkoord
                }
                val stap = verwachting.stap(Achtste(volgnummer, frame, achtste, maat, index, geval.bpm), frame) ?: continue
                stappen += stap
                val doe = if (toeval.nextDouble() < kans) ingreep else Ingreep.GOED
                val richting = if (toeval.nextBoolean()) 1 else -1
                val verschuiving = richting * when (doe) {
                    Ingreep.MS20 -> 20.0
                    Ingreep.MS60 -> 60.0
                    Ingreep.MS120 -> 120.0
                    else -> 0.0
                }
                val mens = if (doe.name.startsWith("MS")) 0.0 else toeval.nextDouble(-10.0, 10.0)
                val moment = (frame + (verschuiving + mens) * SAMPLERATE / 1000).roundToInt()
                if (stap.demptik) {
                    when (doe) {
                        Ingreep.WEGGELATEN -> Unit
                        // Verkeerd is hier: gewoon plukken in plaats van dempen.
                        Ingreep.VERKEERD -> for (snaar in 2..4) gitaar.pluk(snaar, akkoord.midi(snaar)!!, moment, -9.0)
                        else -> gitaar.demptik(moment, toeval.nextDouble(-6.0, 0.0))
                    }
                    gedaan[Triple(maat, index, 0)] = doe to verschuiving
                    continue
                }
                // Bij weglaten en misgrijpen treft het één noot van de stap; de rest gaat goed.
                val slachtoffer = toeval.nextInt(stap.noten.size)
                stap.noten.forEachIndexed { i, noot ->
                    val perNoot = doe == Ingreep.WEGGELATEN || doe == Ingreep.VERKEERD
                    val echt = if (perNoot && i != slachtoffer) Ingreep.GOED else doe
                    gedaan[Triple(maat, index, noot.midi)] = echt to verschuiving
                    if (echt == Ingreep.WEGGELATEN) return@forEachIndexed
                    val midi = if (echt == Ingreep.VERKEERD) noot.midi + listOf(-3, -2, -1, 1, 2, 3).random(toeval) else noot.midi
                    val sterkte = toeval.nextDouble(-7.0, 0.0) - 6
                    gitaar.pluk(noot.snaar, maxOf(midi, 38), moment + toeval.nextInt(0, 240), sterkte)
                }
            }
        }
        val opname = gitaar.opname(ruisDb, galm)
        val luisteraar = PatroonLuisteraar(SAMPLERATE, strengheid, ruisDb + 4)
        stappen.forEach(luisteraar::verwacht)
        val uit = mutableListOf<Gespeeld>()
        val blok = FloatArray(blokgrootte)
        var p = 0
        while (p + blok.size <= opname.size) {
            opname.copyInto(blok, 0, p, p + blok.size)
            for (o in luisteraar.voegToe(blok)) {
                val (wat, ms) = gedaan.getValue(Triple(o.maat, o.stap, o.midi ?: 0))
                uit += Gespeeld(wat, ms, o, stappen.first { it.maat == o.maat && it.stap == o.stap }.noten.size)
            }
            p += blok.size
        }
        check(uit.size == gedaan.size) { "elke noot hoort precies één oordeel te krijgen: ${uit.size} van ${gedaan.size}" }
        return uit
    }

    fun alles(
        bron: Klankbron, ingreep: Ingreep, kans: Double, gevallen: List<Geval> = gevallen(),
        strengheid: Strengheid = Strengheid.NORMAAL, ruisDb: Double = -62.0, zaad: Int = 1,
        ontstemming: Int = 0, galm: Double = 0.15,
    ): List<Pair<Geval, List<Gespeeld>>> = gevallen.parallelStream()
        .map { it to speel(it, bron, ingreep, kans, strengheid, ruisDb, zaad, ontstemming, galm) }.toList()

    fun verdeling(lijst: List<Gespeeld>): String {
        if (lijst.isEmpty()) return "geen"
        return Oordeel.entries.joinToString("  ") { o ->
            "%s %.1f%%".format(o.naam, 100.0 * lijst.count { it.oordeel.oordeel == o } / lijst.size)
        } + "  (n=${lijst.size})"
    }
}
