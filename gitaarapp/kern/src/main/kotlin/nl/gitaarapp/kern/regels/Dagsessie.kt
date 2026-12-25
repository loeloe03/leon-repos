package nl.gitaarapp.kern.regels

enum class Bloksoort(val titel: String, val minuten: Int) {
    WISSELS("Akkoordwissels", 4),
    PATROON("Patroon van de week", 8),
    DRIEKLANKEN("Drieklanken", 4),
    MUZIEK("Muziek maken", 4),
}

const val WISSEL_BPM = 60

/**
 * Tijd van de vier blokken. Telt alleen tijd dat het blok echt loopt. De klok komt van buiten
 * ([nuMs], monotoon), zodat pauzes en een scherm dat uitgaat niets kunnen scheeftrekken.
 */
data class Dagsessie(
    val geoefendMs: Map<Bloksoort, Long> = emptyMap(),
    val klaar: Set<Bloksoort> = emptySet(),
    val actief: Bloksoort? = null,
    /** Moment van de laatste start; null betekent pauze. */
    val gestartOpMs: Long? = null,
) {
    val loopt: Boolean get() = gestartOpMs != null

    fun geoefend(blok: Bloksoort, nuMs: Long): Long =
        (geoefendMs[blok] ?: 0L) + if (blok == actief && gestartOpMs != null) (nuMs - gestartOpMs).coerceAtLeast(0) else 0L

    fun resterend(nuMs: Long): Long =
        actief?.let { (it.minuten * 60_000L - geoefend(it, nuMs)).coerceAtLeast(0) } ?: 0L

    fun totaalMs(nuMs: Long): Long = Bloksoort.entries.sumOf { geoefend(it, nuMs) }

    /** Afgerond op hele minuten, maar kort oefenen telt niet als nul. */
    fun minuten(nuMs: Long): Int {
        val ms = totaalMs(nuMs)
        return if (ms <= 0) 0 else maxOf(1, Math.round(ms / 60_000.0).toInt())
    }

    fun begin(blok: Bloksoort, nuMs: Long): Dagsessie =
        pauze(nuMs).copy(actief = blok, gestartOpMs = nuMs, klaar = klaar - blok)

    fun pauze(nuMs: Long): Dagsessie {
        val blok = actief ?: return this
        if (gestartOpMs == null) return this
        return copy(geoefendMs = geoefendMs + (blok to geoefend(blok, nuMs)), gestartOpMs = null)
    }

    fun verder(nuMs: Long): Dagsessie = if (actief == null || loopt) this else copy(gestartOpMs = nuMs)

    fun rondAf(nuMs: Long): Dagsessie {
        val blok = actief ?: return this
        return pauze(nuMs).copy(actief = null, klaar = klaar + blok)
    }

    /** Eerste blok dat nog niet klaar is. */
    val volgende: Bloksoort? get() = Bloksoort.entries.firstOrNull { it !in klaar }
}
