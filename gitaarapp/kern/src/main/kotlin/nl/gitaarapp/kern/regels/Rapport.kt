package nl.gitaarapp.kern.regels

import kotlinx.serialization.Serializable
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
        fun van(oordelen: List<NootOordeel>): Rapport = (Telling() + oordelen).rapport()
    }
}

/** Optelbare tussenstand, klein genoeg om tijdens het oefenen te bewaren. */
@Serializable
data class Telling(
    val stappen: Map<Int, Groep> = emptyMap(),
    val akkoorden: Map<String, Groep> = emptyMap(),
    val onzeker: Int = 0,
    val metAfwijking: Int = 0,
    val afwijkingSom: Double = 0.0,
    val grootteSom: Double = 0.0,
) {
    @Serializable
    data class Groep(val noten: Int = 0, val goed: Int = 0) {
        val aandeelFout: Double get() = if (noten == 0) 0.0 else (noten - goed).toDouble() / noten
        operator fun plus(ander: Groep) = Groep(noten + ander.noten, goed + ander.goed)
    }

    operator fun plus(oordelen: List<NootOordeel>): Telling {
        val zeker = oordelen.filter { it.oordeel != Oordeel.ONZEKER }
        val afwijkingen = zeker.mapNotNull { it.afwijkingMs }
        return Telling(
            stappen = stappen.erbij(zeker) { it.stap },
            akkoorden = akkoorden.erbij(zeker) { it.akkoord },
            onzeker = onzeker + oordelen.size - zeker.size,
            metAfwijking = metAfwijking + afwijkingen.size,
            afwijkingSom = afwijkingSom + afwijkingen.sum(),
            grootteSom = grootteSom + afwijkingen.sumOf(::abs),
        )
    }

    fun rapport(): Rapport {
        val beoordeeld = stappen.values.sumOf { it.noten }
        val goed = stappen.values.sumOf { it.goed }
        return Rapport(
            beoordeeld = beoordeeld,
            goed = goed,
            onzeker = onzeker,
            percentageGoed = if (beoordeeld == 0) null else 100.0 * goed / beoordeeld,
            gemiddeldeAfwijkingMs = if (metAfwijking == 0) null else afwijkingSom / metAfwijking,
            spreidingMs = if (metAfwijking == 0) null else grootteSom / metAfwijking,
            zwaksteStap = zwakste(stappen),
            zwaksteAkkoord = zwakste(akkoorden),
        )
    }

    /** De groep met het grootste deel fout, of null als er niets fout ging. */
    private fun <T> zwakste(groepen: Map<T, Groep>): T? =
        groepen.filterValues { it.noten >= MINIMUM_PER_GROEP && it.aandeelFout > 0 }.maxByOrNull { it.value.aandeelFout }?.key

    private fun <T> Map<T, Groep>.erbij(oordelen: List<NootOordeel>, sleutel: (NootOordeel) -> T): Map<T, Groep> =
        this + oordelen.groupBy(sleutel).mapValues { (k, lijst) ->
            (this[k] ?: Groep()) + Groep(lijst.size, lijst.count { it.oordeel == Oordeel.GOED })
        }

    private companion object {
        const val MINIMUM_PER_GROEP = 2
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
