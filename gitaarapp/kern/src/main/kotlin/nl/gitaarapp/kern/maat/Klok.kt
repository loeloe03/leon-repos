package nl.gitaarapp.kern.maat

import kotlin.math.abs
import kotlin.math.roundToLong

/**
 * Koppelt framenummers van een audiostroom aan de monotone systeemklok, met de tijdstempels die
 * Android geeft. Zo is een moment uit de luidspreker terug te vinden op de klok van de microfoon.
 */
class Klok(private val samplerate: Int) {
    @Volatile
    private var nulpuntNs = Double.NaN

    val bekend: Boolean get() = !nulpuntNs.isNaN()

    /** Kleine schommelingen worden uitgemiddeld; een sprong (andere uitgang, hapering) direct gevolgd. */
    fun werkBij(frame: Long, tijdNs: Long) {
        val nieuw = tijdNs - frame * NS / samplerate
        val oud = nulpuntNs
        nulpuntNs = if (oud.isNaN() || abs(nieuw - oud) > SPRONG_NS) nieuw else oud + GEWICHT * (nieuw - oud)
    }

    fun wis() {
        nulpuntNs = Double.NaN
    }

    fun tijdNs(frame: Long): Long = (nulpuntNs + frame * NS / samplerate).roundToLong()

    fun frame(tijdNs: Long): Long = ((tijdNs - nulpuntNs) * samplerate / NS).roundToLong()

    private companion object {
        const val NS = 1e9
        const val SPRONG_NS = 20e6
        const val GEWICHT = 0.1
    }
}
