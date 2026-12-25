package nl.gitaarapp.kern.hals

import nl.gitaarapp.kern.inhoud.Instrument
import nl.gitaarapp.kern.inhoud.Noot

/** Drie naast elkaar gelegen snaren, van laag naar hoog. */
enum class Snarengroep(val snaren: List<Int>, val naam: String) {
    HOOG(listOf(3, 2, 1), "3-2-1"),
    MIDDEN(listOf(4, 3, 2), "4-3-2"),
}

data class Drieklank(val grondtoon: Int, val mineur: Boolean) {
    val naam: String get() = Noot.naam(grondtoon) + if (mineur) "m" else ""

    /** Toonklassen: grondtoon, terts, kwint. */
    val tonen: List<Int>
        get() = listOf(0, if (mineur) 3 else 4, 7).map { Math.floorMod(grondtoon + it, 12) }

    companion object {
        fun van(naam: String): Drieklank {
            val mineur = naam.endsWith("m")
            return Drieklank(Noot.toonklasse(naam.removeSuffix("m")), mineur)
        }
    }
}

enum class Omkering(val naam: String) {
    GRONDLIGGING("grondligging"),
    EERSTE("eerste omkering"),
    TWEEDE("tweede omkering"),
}

/** Eén gesloten vorm op de hals. [frets] en [noten] horen bij de snaren van [groep]. */
data class Drieklankvorm(
    val drieklank: Drieklank,
    val groep: Snarengroep,
    val omkering: Omkering,
    val frets: List<Int>,
    val noten: List<Int>,
) {
    /** Positie (0..2) van de grondtoon binnen de vorm. */
    val grondtoonPositie: Int get() = noten.indexOfFirst { Math.floorMod(it, 12) == drieklank.grondtoon }

    val fretnaam: String get() = frets.joinToString("-")
}

object Drieklankvormen {
    const val HOOGSTE_FRET = 12

    /**
     * Kies een omkering, zet de eerste toon op de laagste snaar en neem per volgende snaar de
     * eerstvolgende hogere akkoordtoon. Vormen buiten fret 0 t/m 12 vallen weg.
     */
    fun van(
        drieklank: Drieklank,
        groep: Snarengroep,
        instrument: Instrument = Instrument.AKOESTISCH,
    ): List<Drieklankvorm> {
        val laagsteOpen = instrument.open(groep.snaren.first())
        return Omkering.entries.flatMap { omkering ->
            val toon = drieklank.tonen[omkering.ordinal]
            (laagsteOpen..laagsteOpen + HOOGSTE_FRET)
                .filter { Math.floorMod(it, 12) == toon }
                .mapNotNull { start -> vorm(drieklank, groep, omkering, start, instrument) }
        }.sortedBy { it.frets.first() }
    }

    private fun vorm(
        drieklank: Drieklank, groep: Snarengroep, omkering: Omkering, start: Int, instrument: Instrument,
    ): Drieklankvorm? {
        val noten = generateSequence(start) { vorige ->
            (vorige + 1..vorige + 12).first { Math.floorMod(it, 12) in drieklank.tonen }
        }.take(groep.snaren.size).toList()
        val frets = noten.mapIndexed { i, noot -> noot - instrument.open(groep.snaren[i]) }
        if (frets.any { it !in 0..HOOGSTE_FRET }) return null
        return Drieklankvorm(drieklank, groep, omkering, frets, noten)
    }
}
