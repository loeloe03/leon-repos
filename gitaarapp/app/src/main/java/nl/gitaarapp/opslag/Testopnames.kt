package nl.gitaarapp.opslag

import nl.gitaarapp.kern.luisteren.Testopname
import nl.gitaarapp.kern.luisteren.Wav
import java.io.File
import java.io.OutputStream

/** Eigen testopnames als WAV in de opslag van de app. Het label zit in de bestandsnaam. */
class Testopnames(private val map: File) {
    data class Bestand(val bestand: File, val opname: Testopname, val seconden: Double)

    fun alle(): List<Bestand> = map.listFiles { f -> f.name.endsWith(".wav") }.orEmpty()
        .sortedByDescending { it.lastModified() }
        .map { Bestand(it, Testopname.lees(it.name), (it.length() - KOP).coerceAtLeast(0) / 2.0 / nl.gitaarapp.kern.geluid.SAMPLERATE) }

    fun bewaar(opname: Testopname, samples: FloatArray, samplerate: Int): File {
        map.mkdirs()
        val naam = opname.bestandsnaam
        // Zelfde naam nog eens gebruikt: een volgnummer in plaats van overschrijven.
        val bestand = generateSequence(1) { it + 1 }
            .map { nr -> File(map, if (nr == 1) naam else naam.removeSuffix(".wav") + "-$nr.wav") }
            .first { !it.exists() }
        bestand.writeBytes(Wav.schrijf(samples, samplerate))
        return bestand
    }

    fun verwijder(bestand: Bestand) {
        bestand.bestand.delete()
    }

    fun exporteer(bestand: Bestand, naar: OutputStream) {
        bestand.bestand.inputStream().use { it.copyTo(naar) }
    }

    private companion object {
        const val KOP = 44L
    }
}
