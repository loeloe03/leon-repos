package nl.gitaarapp.kern.regels

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import nl.gitaarapp.kern.inhoud.Week
import nl.gitaarapp.kern.luisteren.Strengheid
import nl.gitaarapp.kern.maat.Geluidskeuze

enum class Thema(val naam: String) {
    SYSTEEM("Volg telefoon"),
    LICHT("Licht"),
    DONKER("Donker"),
}

/** Een dagsessie die nog niet is opgeslagen, zodat hij een herstart van de app overleeft. */
@Serializable
data class BewaardeDag(
    /** Begin van de sessie, milliseconden sinds 1970 (UTC). */
    val begonnenOpMs: Long,
    /** Week waarin de sessie begon. */
    val week: Int? = null,
    val geoefendMs: Map<Bloksoort, Long> = emptyMap(),
    val klaar: Set<Bloksoort> = emptySet(),
    val actief: Bloksoort? = null,
    val telling: Telling = Telling(),
) {
    /** Komt altijd gepauzeerd terug: na een herstart loopt er niets. */
    fun sessie(): Dagsessie = Dagsessie(geoefendMs, klaar, actief)
}

/** Instellingen en voortgang. Nieuwe velden krijgen een standaardwaarde, zodat oude bestanden leesbaar blijven. */
@Serializable
data class Voorkeuren(
    val week: Int = 1,
    /** Tempo per weeknummer; ontbreekt een week, dan geldt het starttempo. */
    val tempos: Map<Int, Int> = emptyMap(),
    val strengheid: Strengheid = Strengheid.NORMAAL,
    val thema: Thema = Thema.SYSTEEM,
    val geluid: Geluidskeuze = Geluidskeuze.GITAAR_EN_TIK,
    val luisteren: Boolean = false,
    val trapAan: Boolean = true,
    val trapStap: Int = 2,
    val trapMaten: Int = 8,
    /** Geijkte vertraging per audio-uitgang. */
    val vertragingMs: Map<String, Double> = emptyMap(),
    val quizfouten: Map<String, Int> = emptyMap(),
    val dag: BewaardeDag? = null,
) {
    fun tempo(week: Week): Int = tempos[week.nr] ?: week.startBpm

    fun trap(doel: Int): Tempotrap? = if (trapAan) Tempotrap(trapStap, trapMaten, doel) else null

    companion object {
        private val json = Json {
            ignoreUnknownKeys = true
            coerceInputValues = true
            encodeDefaults = true
        }

        fun schrijf(voorkeuren: Voorkeuren): String = json.encodeToString(serializer(), voorkeuren)

        /** Gooit een [IllegalArgumentException] als de tekst onleesbaar is. */
        fun lees(tekst: String): Voorkeuren = json.decodeFromString(serializer(), tekst)
    }
}
