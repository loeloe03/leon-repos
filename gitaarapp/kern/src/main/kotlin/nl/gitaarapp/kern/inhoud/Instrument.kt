package nl.gitaarapp.kern.inhoud

import kotlin.math.ln
import kotlin.math.pow

/**
 * Snaren heten 6 (dik) t/m 1 (dun), zoals op papier. Alle noten zijn MIDI-nummers.
 * Een elektrische gitaar kan later een tweede [Instrument] worden; de rest van de code
 * krijgt het instrument altijd mee en neemt niets aan over het type.
 */
data class Instrument(
    val id: String,
    val naam: String,
    /** Open snaren van snaar 6 naar snaar 1. */
    val openSnaren: List<Int>,
) {
    fun open(snaar: Int): Int = openSnaren[openSnaren.size - snaar]

    companion object {
        val AKOESTISCH = Instrument("akoestisch", "Akoestisch", listOf(40, 45, 50, 55, 59, 64))
    }
}

object Noot {
    private val NAMEN = listOf("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")

    fun naam(midi: Int): String = NAMEN[Math.floorMod(midi, 12)]

    fun toonklasse(naam: String): Int = NAMEN.indexOf(naam).also { require(it >= 0) { "Onbekende noot: $naam" } }

    val grondtonen: List<String> get() = NAMEN

    fun frequentie(midi: Double): Double = 440.0 * 2.0.pow((midi - 69.0) / 12.0)

    fun frequentie(midi: Int): Double = frequentie(midi.toDouble())

    fun midi(frequentie: Double): Double = 69.0 + 12.0 * ln(frequentie / 440.0) / ln(2.0)
}
