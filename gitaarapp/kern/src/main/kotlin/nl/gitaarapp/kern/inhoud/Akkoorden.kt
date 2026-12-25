package nl.gitaarapp.kern.inhoud

/** [frets] loopt van snaar 6 naar snaar 1; `x` betekent niet spelen. */
data class Akkoord(
    val naam: String,
    val frets: String,
    val b1: Int,
    val b2: Int,
) {
    init {
        require(frets.length == 6) { "$naam: zes snaren verwacht" }
        require(fret(b1) != null && fret(b2) != null) { "$naam: duimsnaar mag geen x zijn" }
    }

    /** Fret op [snaar] (6..1), of null als de snaar niet klinkt. */
    fun fret(snaar: Int): Int? = frets[6 - snaar].let { if (it == 'x') null else it.digitToInt() }

    fun midi(snaar: Int, instrument: Instrument = Instrument.AKOESTISCH): Int? =
        fret(snaar)?.let { instrument.open(snaar) + it }

    /** Klinkende snaren van laag naar hoog. */
    val snaren: List<Int> get() = (6 downTo 1).filter { fret(it) != null }
}

object Akkoorden {
    val alle = listOf(
        Akkoord("C", "x32010", 5, 4),
        Akkoord("G", "320003", 6, 4),
        Akkoord("D", "x00232", 4, 5),
        Akkoord("A", "x02220", 5, 4),
        Akkoord("E", "022100", 6, 4),
        Akkoord("Am", "x02210", 5, 4),
        Akkoord("Em", "022000", 6, 4),
        Akkoord("Dm", "x00231", 4, 5),
        Akkoord("F", "x33211", 4, 5),
    )

    private val opNaam = alle.associateBy { it.naam }

    fun van(naam: String): Akkoord = opNaam[naam] ?: error("Onbekend akkoord: $naam")

    fun reeks(namen: String): List<Akkoord> = namen.trim().split(Regex("\\s+")).map(::van)
}

data class Akkoordschema(val akkoorden: List<Akkoord>) {
    val naam: String get() = akkoorden.joinToString(" ") { it.naam }

    companion object {
        fun van(namen: String) = Akkoordschema(Akkoorden.reeks(namen))
    }
}

object Akkoordschemas {
    val alle: List<Akkoordschema> = listOf(
        "Am", "Am E", "C G", "C G Am Em", "Am G C E", "G D Em C",
        "A D E A", "Em D C D", "Am G F E", "C Am F G", "Dm C Am G",
    ).map(Akkoordschema::van)
}
