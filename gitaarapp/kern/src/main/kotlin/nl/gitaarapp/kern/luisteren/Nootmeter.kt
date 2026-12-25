package nl.gitaarapp.kern.luisteren

import nl.gitaarapp.kern.inhoud.Noot
import kotlin.math.abs
import kotlin.math.max

/** Meting van één boventoon van een verwachte noot. */
class Boventoon(
    val nr: Int,
    val db: Double,
    /** Hoeveel sterker dan vlak voor de aanslag. */
    val stijging: Double,
    /** Hoeveel sterker dan de halve tonen ernaast. */
    val piek: Double,
    /** Valt samen met een boventoon van een andere noot in dezelfde stap. */
    val gedeeld: Boolean,
) {
    val bewijs: Double
        get() = ((stijging - 1.0) / 6.0).coerceIn(0.0, 1.0) * ((piek - 2.0) / 9.0).coerceIn(0.0, 1.0)
}

class Nootmeting(val midi: Int, val boventonen: List<Boventoon>) {
    val eigen: List<Boventoon> = boventonen.filter { !it.gedeeld }

    /** 0 = geen nieuw geluid op deze noot, 1 = duidelijk nieuw. Gemiddelde van de twee beste boventonen. */
    val bewijs: Double = top(eigen)
    val bewijsAlles: Double = top(boventonen)

    /** Sterkste eigen boventoon; bij een noot die helemaal overlapt de sterkste gedeelde. */
    val niveauDb: Double = (eigen.ifEmpty { boventonen }).maxOf { it.db }

    /** Zoals [bewijs], maar kijkt alleen of de noot nu klinkt en niet of hij nieuw is. */
    val helderheid: Double =
        eigen.map { ((it.piek - 2.0) / 9.0).coerceIn(0.0, 1.0) }.sortedDescending().take(2).let { if (it.isEmpty()) 0.0 else it.average() }

    val sterksteStijging: Double = (eigen.ifEmpty { boventonen }).filter { it.piek > 3 }.maxOfOrNull { it.stijging } ?: 0.0

    /** Hoeveel dB deze noot gemiddeld sterker is dan [ander], over boventonen die geen van beide delen. */
    fun voorsprongOp(ander: Nootmeting): Double {
        val verschillen = boventonen.zip(ander.boventonen)
            .filter { (a, b) -> !a.gedeeld && !b.gedeeld }
            .map { (a, b) -> (a.db - b.db).coerceIn(-20.0, 20.0) }
        return when (verschillen.size) {
            0 -> -20.0
            // Eén boventoon is te mager voor een beschuldiging, wel genoeg voor twijfel.
            1 -> minOf(verschillen[0], PatroonLuisteraar.TWIJFEL_VANAF_DB)
            else -> verschillen.average()
        }
    }

    val gemiddeldDb: Double get() = boventonen.map { it.db }.average()

    private fun top(lijst: List<Boventoon>): Double {
        if (lijst.isEmpty()) return 0.0
        val beste = lijst.map { it.bewijs }.sortedDescending()
        return (beste[0] + (beste.getOrNull(1) ?: 0.0)) / 2
    }
}

/**
 * Meet verwachte noten in het stuk na een aanslag en vergelijkt met vlak ervoor. Zo telt een
 * doorklinkende oude noot niet als nieuw.
 */
class Nootmeter(private val samplerate: Int, private val bron: Ringbuffer) {
    private val na = Spectrum(samplerate)
    private val voor = Spectrum(samplerate)

    /** Niveau in dB waaronder niets meer telt. */
    var bodemDb = -95.0

    var naMs = 0.0
        private set

    /** [tot] is het laatste samplenummer dat nog bij deze aanslag hoort. */
    fun richt(aanslag: Long, tot: Long, beginMs: Double = BEGIN_MS) {
        val begin = aanslag + ms(beginMs)
        val lengte = (minOf(tot, begin + ms(LENGTE_MS)) - begin).toInt().coerceAtLeast(ms(MINIMAAL_MS).toInt())
        na.meet(bron, begin, lengte)
        naMs = lengte * 1000.0 / samplerate
        val voorLengte = ms(VOOR_MS).toInt()
        voor.meet(bron, aanslag - ms(GAT_MS) - voorLengte, voorLengte)
    }

    /**
     * [samen] zijn de andere noten van dezelfde stap, [klinkend] de noten die van eerder nog
     * kunnen doorklinken. Beide verklaren energie naast de gemeten noot.
     */
    fun meet(midi: Int, samen: List<Int>, klinkend: List<Int>): Nootmeting {
        val grond = Noot.frequentie(midi)
        val aantal = if (midi < LAAG) 6 else 4
        val breedte = 1000.0 / naMs * 1.6
        val boventonen = (1..aantal).filter { grond * it < MAX_HZ }.map { h ->
            val f = grond * h
            val sterkte = max(na.db(f), bodemDb)
            val eerder = max(voor.db(f), bodemDb)
            val achtergrond = BUREN.mapNotNull { buur ->
                val fb = Noot.frequentie(midi + buur) * h
                val verklaard = abs(fb - f) < breedte || (samen + klinkend).any { raakt(it, fb, breedte) }
                if (verklaard) null else max(na.db(fb), bodemDb)
            }.sorted()
            // Middelste waarde: één losse uitschieter mag de vergelijking niet bederven.
            val naast = if (achtergrond.isEmpty()) sterkte - ZONDER_BUREN else achtergrond[achtergrond.size / 2]
            Boventoon(h, sterkte, sterkte - eerder, sterkte - naast, samen.any { raakt(it, f, breedte) })
        }
        return Nootmeting(midi, boventonen)
    }

    /**
     * Voor een noot waarvan elke boventoon samenvalt met die van een lagere noot (octaaf, duodeciem).
     * Alleen de lage noot geeft een vloeiend verloop; klinkt de hoge mee, dan steken de gedeelde
     * boventonen uit boven hun buren. Geeft dat overschot in dB, of null als het niet te meten is.
     */
    fun overschot(midi: Int, lager: Int): Double? {
        val veelvoud = Math.round(Noot.frequentie(midi) / Noot.frequentie(lager)).toInt()
        if (veelvoud < 2) return null
        val grond = Noot.frequentie(lager)
        fun db(h: Int) = max(na.db(grond * h), bodemDb)
        return listOf(1, 2).map { j -> db(j * veelvoud) - (db(j * veelvoud - 1) + db(j * veelvoud + 1)) / 2 }.average()
    }

    /** Niveau van [meting] ten opzichte van het sterkste dat na de aanslag klinkt. */
    fun relatiefDb(meting: Nootmeting): Double = meting.niveauDb - na.sterksteDb(70.0, 2_500.0)

    /** Niveau van alleen de grondtoon van [midi] ten opzichte van het sterkste dat klinkt. */
    fun grondtoonDb(midi: Int): Double = max(na.db(Noot.frequentie(midi)), bodemDb) - na.sterksteDb(70.0, 2_500.0)

    /**
     * Klinkt eigenlijk de noot een octaaf lager? Die heeft alle boventonen van [midi] ook, maar
     * daarnaast zijn eigen grondtoon en oneven boventonen.
     */
    fun octaafLager(midi: Int): Boolean {
        val lager = meet(midi - 12, emptyList(), emptyList()).boventonen
        fun klinkt(nr: Int) = (lager.getOrNull(nr - 1)?.bewijs ?: 0.0) >= PatroonLuisteraar.DUIDELIJK
        return klinkt(1) && (klinkt(3) || klinkt(5))
    }

    /**
     * Mist [midi] zijn grondtoon? Dan komen de boventonen van andere noten: van die een octaaf
     * hoger bijvoorbeeld, of van een optelsom van twee akkoordnoten.
     */
    fun zonderGrondtoon(midi: Int): Boolean {
        val boventonen = meet(midi, emptyList(), emptyList()).boventonen
        return boventonen.first().db < boventonen.drop(1).maxOf { it.db } - GRONDTOON_TEKORT_DB
    }

    /** Heeft [midi] een boventoon binnen [breedte] Hz van [f]? */
    private fun raakt(midi: Int, f: Double, breedte: Double): Boolean {
        val grond = Noot.frequentie(midi)
        val nr = Math.round(f / grond)
        return nr in 1..14 && abs(nr * grond - f) < breedte
    }

    private fun ms(ms: Double): Long = (ms * samplerate / 1000).toLong()

    companion object {
        const val BEGIN_MS = 12.0
        const val LENGTE_MS = 150.0
        const val MINIMAAL_MS = 60.0
        const val VOOR_MS = 90.0
        const val GAT_MS = 6.0
        const val LAAG = 52
        const val MAX_HZ = 5_000.0
        const val ZONDER_BUREN = 8.0
        const val GRONDTOON_TEKORT_DB = 18.0
        val BUREN = listOf(-3, -2, -1, 1, 2, 3)
    }
}
