package nl.gitaarapp.kern.regels

import nl.gitaarapp.kern.inhoud.Week

enum class Gevoel(val naam: String, val verschil: Int) {
    TE_LASTIG("Te lastig", -5),
    GING_GOED("Ging goed", +3),
    TE_MAKKELIJK("Te makkelijk", +8),
}

object Temporegels {
    const val LAAGSTE_OEFENTEMPO = 40
    const val METRONOOM_MIN = 30
    const val METRONOOM_MAX = 220
    const val MINIMUM_VOOR_OMHOOG = 70.0

    fun begrens(bpm: Int): Int = bpm.coerceIn(METRONOOM_MIN, METRONOOM_MAX)

    /** [percentageGoed] is null als er niet is geluisterd (of alles onzeker was). */
    fun naSessie(bpm: Int, gevoel: Gevoel, weekdoel: Int, percentageGoed: Double?): Int {
        val nieuw = (bpm + gevoel.verschil).coerceIn(LAAGSTE_OEFENTEMPO, maxOf(weekdoel, LAAGSTE_OEFENTEMPO))
        val magOmhoog = percentageGoed == null || percentageGoed >= MINIMUM_VOOR_OMHOOG
        return if (!magOmhoog && nieuw > bpm) bpm else nieuw
    }
}

object Weekregels {
    const val MINIMUM_SESSIES = 3

    /** Alleen een voorstel: de gebruiker beslist. Geeft null als er niets voor te stellen is. */
    fun voorstel(week: Week, bpm: Int, sessiesInWeek: Int, laatsteWeek: Int): Int? =
        if (bpm >= week.doelBpm && sessiesInWeek >= MINIMUM_SESSIES && week.nr < laatsteWeek) week.nr + 1 else null
}

/** Vaste tempotrap: +[stap] bpm na elke [maten] maten, tot [doel]. */
data class Tempotrap(val stap: Int = 2, val maten: Int = 8, val doel: Int) {
    init {
        require(stap in STAPPEN && maten in MATEN)
    }

    fun volgende(bpm: Int): Int = if (bpm >= doel) bpm else minOf(bpm + stap, doel)

    /** Slimme trap, als er geluisterd wordt. [percentageGoed] null = niets te beoordelen. */
    fun slim(bpm: Int, percentageGoed: Double?): Int = when {
        percentageGoed == null -> bpm
        percentageGoed >= OMHOOG_VANAF -> volgende(bpm)
        percentageGoed >= GELIJK_VANAF -> bpm
        bpm <= Temporegels.LAAGSTE_OEFENTEMPO -> bpm
        else -> (bpm - OMLAAG).coerceAtLeast(Temporegels.LAAGSTE_OEFENTEMPO)
    }

    companion object {
        val STAPPEN = listOf(1, 2, 4)
        val MATEN = listOf(4, 8, 16)
        const val OMHOOG_VANAF = 85.0
        const val GELIJK_VANAF = 60.0
        const val OMLAAG = 5
    }
}
