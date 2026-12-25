package nl.gitaarapp.kern.regels

import nl.gitaarapp.kern.inhoud.Stap
import nl.gitaarapp.kern.inhoud.Vinger
import nl.gitaarapp.kern.luisteren.NootOordeel
import nl.gitaarapp.kern.luisteren.Oordeel
import kotlin.math.abs
import kotlin.math.roundToInt

/** Samenvatting van een ronde of sessie. Onzekere noten tellen nergens als fout. */
data class Rapport(
    val beoordeeld: Int,
    val goed: Int,
    val onzeker: Int,
    val percentageGoed: Double?,
    /** Negatief is gemiddeld te vroeg. */
    val gemiddeldeAfwijkingMs: Double?,
    /** Gemiddelde grootte van de afwijking, ongeacht de richting. Kleiner is strakker. */
    val spreidingMs: Double?,
    val zwaksteStap: Int?,
    val zwaksteAkkoord: String?,
) {
    companion object {
        private const val MINIMUM_PER_GROEP = 2

        fun van(oordelen: List<NootOordeel>): Rapport {
            val zeker = oordelen.filter { it.oordeel != Oordeel.ONZEKER }
            val goed = zeker.count { it.oordeel == Oordeel.GOED }
            val afwijkingen = zeker.mapNotNull { it.afwijkingMs }
            return Rapport(
                beoordeeld = zeker.size,
                goed = goed,
                onzeker = oordelen.size - zeker.size,
                percentageGoed = if (zeker.isEmpty()) null else 100.0 * goed / zeker.size,
                gemiddeldeAfwijkingMs = afwijkingen.takeIf { it.isNotEmpty() }?.average(),
                spreidingMs = afwijkingen.takeIf { it.isNotEmpty() }?.map(::abs)?.average(),
                zwaksteStap = zwakste(zeker) { it.stap },
                zwaksteAkkoord = zwakste(zeker) { it.akkoord },
            )
        }

        /** De groep met het grootste deel fout, of null als er niets fout ging. */
        private fun <T> zwakste(oordelen: List<NootOordeel>, sleutel: (NootOordeel) -> T): T? =
            oordelen.groupBy(sleutel)
                .filterValues { it.size >= MINIMUM_PER_GROEP }
                .mapValues { (_, lijst) -> lijst.count { it.oordeel != Oordeel.GOED }.toDouble() / lijst.size }
                .filterValues { it > 0 }
                .maxByOrNull { it.value }?.key
    }
}

/** Wat "Oefen dit stukje" klaarzet: één maat, 10 bpm langzamer. */
data class Oefenstukje(val akkoord: String, val stap: Int, val bpm: Int)

data class Verbeterpunt(val tekst: String, val stukje: Oefenstukje?)

/** Maakt van een ronde hoogstens één concreet verbeterpunt, met vaste regels. */
object Verbeteraar {
    private const val MINIMUM_NOTEN = 2
    private const val AANDEEL_FOUT = 0.25
    private const val MERKBARE_AFWIJKING_MS = 25.0
    private const val LANGZAMER = 10

    private data class Groep(val stap: Int, val vinger: Vinger, val noten: List<NootOordeel>) {
        val fout = noten.count { it.oordeel != Oordeel.GOED }
        val aandeelFout = fout.toDouble() / noten.size
        val afwijkingen = noten.mapNotNull { it.afwijkingMs }
        val gemiddeld = if (afwijkingen.isEmpty()) 0.0 else afwijkingen.average()
        fun deel(o: Oordeel) = noten.count { it.oordeel == o }
    }

    fun van(oordelen: List<NootOordeel>, bpm: Int): Verbeterpunt? {
        val zeker = oordelen.filter { it.oordeel != Oordeel.ONZEKER }
        if (zeker.size < MINIMUM_NOTEN) return null
        val langzamer = (bpm - LANGZAMER).coerceAtLeast(Temporegels.LAAGSTE_OEFENTEMPO)
        val zwakste = zeker.groupBy { it.stap to it.vinger }
            .map { (sleutel, noten) -> Groep(sleutel.first, sleutel.second, noten) }
            .filter { it.noten.size >= MINIMUM_NOTEN && it.aandeelFout >= AANDEEL_FOUT }
            .maxWithOrNull(compareBy({ it.aandeelFout }, { it.fout }, { abs(it.gemiddeld) }))
            ?: return algemeen(zeker, langzamer)

        val plek = "${naam(zwakste.vinger)} op ${Stap.telnaam(zwakste.stap)}"
        val akkoord = zwaksteAkkoord(zwakste.noten)
        val stukje = Oefenstukje(akkoord, zwakste.stap, langzamer)
        val advies = "Speel vier maten op $langzamer bpm."
        val timing = zwakste.deel(Oordeel.VROEG) + zwakste.deel(Oordeel.LAAT)
        val gemist = zwakste.deel(Oordeel.GEMIST)
        val andere = zwakste.deel(Oordeel.ANDERE_NOOT)
        val aantal = "${zwakste.fout} van de ${zwakste.noten.size} keer"
        val tekst = when {
            timing >= gemist && timing >= andere && abs(zwakste.gemiddeld) >= MERKBARE_AFWIJKING_MS ->
                "Je $plek komt gemiddeld ${ms(zwakste.gemiddeld)}. $advies"
            timing >= gemist && timing >= andere ->
                "Je $plek komt wisselend te vroeg en te laat. $advies"
            andere > gemist ->
                "Je $plek klonk $aantal als een andere noot, vooral bij $akkoord. Controleer je greep en speel vier maten op $langzamer bpm."
            zwakste.vinger == Vinger.TIK ->
                "Je demptik op ${Stap.telnaam(zwakste.stap)} hoorde ik $aantal niet. $advies"
            else ->
                "Je $plek hoorde ik $aantal niet, vooral bij $akkoord. $advies"
        }
        return Verbeterpunt(tekst, stukje)
    }

    /** Geen stap springt eruit. Dan alleen iets zeggen over de timing als geheel. */
    private fun algemeen(zeker: List<NootOordeel>, langzamer: Int): Verbeterpunt? {
        val afwijkingen = zeker.mapNotNull { it.afwijkingMs }
        if (afwijkingen.isEmpty()) return null
        val gemiddeld = afwijkingen.average()
        if (abs(gemiddeld) < MERKBARE_AFWIJKING_MS) return null
        val raad = if (gemiddeld < 0) "Wacht op de tel" else "Denk de tel iets eerder"
        return Verbeterpunt(
            "Je speelt over het geheel ${ms(gemiddeld)}. $raad en speel vier maten op $langzamer bpm.",
            zeker.maxBy { abs(it.afwijkingMs ?: 0.0) }.let { Oefenstukje(it.akkoord, it.stap, langzamer) },
        )
    }

    private fun zwaksteAkkoord(noten: List<NootOordeel>): String =
        noten.groupBy { it.akkoord }
            .maxBy { (_, lijst) -> lijst.count { it.oordeel != Oordeel.GOED }.toDouble() / lijst.size }.key

    private fun naam(vinger: Vinger) = if (vinger == Vinger.TIK) "demptik" else "${vinger.naam}-noot"

    private fun ms(afwijking: Double): String {
        val rond = (abs(afwijking) / 5).roundToInt() * 5
        return "$rond ms te " + if (afwijking < 0) "vroeg" else "laat"
    }
}
