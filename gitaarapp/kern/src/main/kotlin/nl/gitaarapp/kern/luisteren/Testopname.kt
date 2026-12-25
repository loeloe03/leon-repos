package nl.gitaarapp.kern.luisteren

import nl.gitaarapp.kern.inhoud.Akkoorden
import nl.gitaarapp.kern.inhoud.Patronen
import nl.gitaarapp.kern.inhoud.Patroon
import nl.gitaarapp.kern.inhoud.Akkoord

/**
 * Label van een eigen testopname, zo in de bestandsnaam dat de herkenning op de computer weet wat
 * er gespeeld is: `patroon5_C-G_60bpm_start96000_eerste-poging.wav` of `vrij_lage-e.wav`.
 */
sealed interface Testopname {
    val naam: String
    val bestandsnaam: String

    /** [startFrame] is het frame waarop tel 1 van de eerste maat hoorde te klinken. */
    data class MetPatroon(
        val patroon: Patroon, val akkoorden: List<Akkoord>, val bpm: Int, val startFrame: Long, override val naam: String,
    ) : Testopname {
        override val bestandsnaam: String
            get() = "patroon${patroon.nr}_${akkoorden.joinToString("-") { it.naam }}_${bpm}bpm_start${startFrame}_${schoon(naam)}.wav"
    }

    data class Vrij(override val naam: String) : Testopname {
        override val bestandsnaam: String get() = "vrij_${schoon(naam)}.wav"
    }

    companion object {
        const val MAXIMAAL_SECONDEN = 15
        private val VORM = Regex("""patroon(\d+)_([A-Za-z#-]+)_(\d+)bpm_start(-?\d+)_(.*)\.wav""")

        fun lees(bestandsnaam: String): Testopname {
            val m = VORM.matchEntire(bestandsnaam)
                ?: return Vrij(bestandsnaam.removePrefix("vrij_").removeSuffix(".wav"))
            val (nr, akkoorden, bpm, start, naam) = m.destructured
            return MetPatroon(Patronen.van(nr.toInt()), akkoorden.split("-").map(Akkoorden::van), bpm.toInt(), start.toLong(), naam)
        }

        private fun schoon(tekst: String): String =
            tekst.trim().lowercase().replace(Regex("[^a-z0-9]+"), "-").trim('-').take(40).ifEmpty { "opname" }
    }
}
