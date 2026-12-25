package nl.gitaarapp.kern.regels

import kotlinx.serialization.Serializable
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId

@Serializable
data class Sessie(
    val id: Long = 0,
    /** Begin van de sessie, milliseconden sinds 1970 (UTC). */
    val tijdMs: Long,
    val week: Int,
    val patroon: Int,
    val bpm: Int,
    val minuten: Int,
    val gevoel: Gevoel,
    val notitie: String = "",
    /** Null als er niet geluisterd is. */
    val percentageGoed: Double? = null,
    val afwijkingMs: Double? = null,
    /** Gemiddelde grootte van de afwijking, ongeacht de richting. */
    val spreidingMs: Double? = null,
    val zwaksteStap: Int? = null,
    val zwaksteAkkoord: String? = null,
    val instrument: String = "akoestisch",
) {
    fun dag(zone: ZoneId): LocalDate = Instant.ofEpochMilli(tijdMs).atZone(zone).toLocalDate()
}

@Serializable
data class Logboekbestand(
    val versie: Int = VERSIE,
    val sessies: List<Sessie>,
    val week: Int? = null,
    /** Tempo per weeknummer. */
    val tempos: Map<Int, Int> = emptyMap(),
) {
    companion object {
        const val VERSIE = 1
    }
}

class LogboekFout(bericht: String) : Exception(bericht)

object Logboek {
    private val json = Json {
        prettyPrint = true
        ignoreUnknownKeys = true
        encodeDefaults = true
    }

    fun schrijf(bestand: Logboekbestand): String = json.encodeToString(Logboekbestand.serializer(), bestand)

    fun lees(tekst: String): Logboekbestand {
        val bestand = try {
            json.decodeFromString(Logboekbestand.serializer(), tekst)
        } catch (e: SerializationException) {
            throw LogboekFout("Dit bestand is geen logboek van de Gitaarapp.")
        } catch (e: IllegalArgumentException) {
            throw LogboekFout("Dit bestand is geen logboek van de Gitaarapp.")
        }
        if (bestand.versie > Logboekbestand.VERSIE) {
            throw LogboekFout("Dit logboek komt uit een nieuwere versie van de app.")
        }
        return bestand
    }

    /** Sessies die er nog niet zijn; het begintijdstip is de sleutel. Zo mag je dubbel importeren. */
    fun nieuw(bestaand: List<Sessie>, geimporteerd: List<Sessie>): List<Sessie> {
        val bekend = bestaand.mapTo(HashSet()) { it.tijdMs }
        return geimporteerd.filter { bekend.add(it.tijdMs) }.map { it.copy(id = 0) }
    }

    fun minutenPerDag(sessies: List<Sessie>, vandaag: LocalDate, zone: ZoneId, dagen: Int = 14): List<Pair<LocalDate, Int>> {
        val perDag = sessies.groupBy { it.dag(zone) }.mapValues { (_, lijst) -> lijst.sumOf { it.minuten } }
        return (dagen - 1 downTo 0).map { vandaag.minusDays(it.toLong()) }.map { it to (perDag[it] ?: 0) }
    }
}
