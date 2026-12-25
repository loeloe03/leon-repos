package nl.gitaarapp.kern.luisteren

import nl.gitaarapp.kern.inhoud.Vinger

enum class Oordeel(val naam: String) {
    GOED("goed"),
    VROEG("vroeg"),
    LAAT("laat"),
    ANDERE_NOOT("andere noot"),
    GEMIST("gemist"),
    ONZEKER("onzeker"),
}

/** Vensters in milliseconden rond het bedoelde moment. */
enum class Strengheid(val naam: String, val goedMs: Double, val buitenMs: Double) {
    RUIM("Ruim", 60.0, 140.0),
    NORMAAL("Normaal", 40.0, 100.0),
    STRENG("Streng", 25.0, 80.0);

    /** Het venster is nooit groter dan 40% van een achtste noot. */
    fun vensterMs(bpm: Double): Double = minOf(buitenMs, DEEL_VAN_ACHTSTE * 30_000.0 / bpm)

    fun goedMs(bpm: Double): Double = minOf(goedMs, vensterMs(bpm))

    companion object {
        const val DEEL_VAN_ACHTSTE = 0.4
    }
}

/**
 * Oordeel over één verwachte noot. [afwijkingMs] is negatief als de noot te vroeg kwam en null
 * als er geen aanslag bij hoorde. [vinger] is de bedoelde vinger uit het patroon: de app kan
 * niet horen welke vinger of snaar er echt gebruikt is.
 */
data class NootOordeel(
    val maat: Int,
    val stap: Int,
    val akkoord: String,
    val vinger: Vinger,
    val midi: Int?,
    val oordeel: Oordeel,
    val afwijkingMs: Double? = null,
    val gehoordeMidi: Int? = null,
)
