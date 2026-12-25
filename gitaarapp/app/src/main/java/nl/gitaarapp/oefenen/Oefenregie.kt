package nl.gitaarapp.oefenen

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.filterNotNull
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import nl.gitaarapp.audio.Luisterwijze
import nl.gitaarapp.audio.Oefenmotor
import nl.gitaarapp.audio.Speelopdracht
import nl.gitaarapp.audio.Uitgang
import nl.gitaarapp.kern.inhoud.Akkoord
import nl.gitaarapp.kern.inhoud.Akkoorden
import nl.gitaarapp.kern.inhoud.Akkoordschema
import nl.gitaarapp.kern.inhoud.Patroon
import nl.gitaarapp.kern.inhoud.Week
import nl.gitaarapp.kern.inhoud.Weken
import nl.gitaarapp.kern.regels.Oefenstukje
import nl.gitaarapp.kern.regels.Temporegels
import nl.gitaarapp.opslag.Bewaarplaats

/** Wat er op het scherm Patronen klaarstaat. */
data class Oefenkeuze(
    val patroon: Patroon,
    val schema: Akkoordschema,
    /** Waar de tempotrap stopt. */
    val doelBpm: Int,
    /** Gezet als alleen de zwakke maat herhaald wordt. */
    val stukje: Oefenstukje? = null,
    /** Tempo van voor het oefenstukje, om naar terug te gaan. */
    val vorigBpm: Int? = null,
) {
    val akkoorden: List<Akkoord> get() = stukje?.let { listOf(Akkoorden.van(it.akkoord)) } ?: schema.akkoorden

    companion object {
        fun van(week: Week) = Oefenkeuze(week.patroon, week.schema, week.doelBpm)
    }
}

/** Zet de juiste oefening met de juiste instellingen klaar en geeft hem aan de [motor]. */
class Oefenregie(
    private val motor: Oefenmotor,
    private val bewaarplaats: Bewaarplaats,
    private val uitgang: StateFlow<Uitgang>,
    private val magLuisteren: () -> Boolean,
    scope: CoroutineScope,
) {
    private val _keuze = MutableStateFlow(Oefenkeuze.van(Weken.van(1)))
    val keuze: StateFlow<Oefenkeuze> = _keuze.asStateFlow()

    init {
        scope.launch {
            val voorkeuren = bewaarplaats.voorkeuren.filterNotNull().first()
            if (!motor.stand.value.bezig) kiesWeek(Weken.van(voorkeuren.week))
        }
    }

    val week: Week get() = Weken.van(bewaarplaats.nu.week)

    /** Zet patroon, akkoorden en tempo van [week] klaar. */
    fun kiesWeek(week: Week) {
        motor.stop()
        motor.wisEindrapport()
        _keuze.value = Oefenkeuze.van(week)
        motor.zetTempo(bewaarplaats.nu.tempo(week))
    }

    fun kiesPatroon(patroon: Patroon) = wijzig { it.copy(patroon = patroon) }

    fun kiesSchema(schema: Akkoordschema) = wijzig { it.copy(schema = schema) }

    fun zetDoel(bpm: Int) = _keuze.update { it.copy(doelBpm = Temporegels.begrens(bpm)) }

    private fun wijzig(verandering: (Oefenkeuze) -> Oefenkeuze) {
        motor.stop()
        motor.wisEindrapport()
        _keuze.update { verandering(it).copy(stukje = null, vorigBpm = null) }
    }

    /** Luisteren kan alleen als het aan staat én de microfoon mag. */
    private fun luisterwijze(): Luisterwijze? {
        val voorkeuren = bewaarplaats.nu
        if (!voorkeuren.luisteren || !magLuisteren()) return null
        return wijze()
    }

    private fun wijze(): Luisterwijze {
        val naar = uitgang.value
        return Luisterwijze(bewaarplaats.nu.strengheid, naar.koptelefoon, bewaarplaats.nu.vertragingMs[naar.sleutel] ?: 0.0)
    }

    fun startPatroon() {
        val voorkeuren = bewaarplaats.nu
        val keuze = _keuze.value
        motor.speel(
            Speelopdracht(
                patroon = keuze.patroon,
                akkoorden = keuze.akkoorden,
                geluid = voorkeuren.geluid,
                trap = if (keuze.stukje == null) voorkeuren.trap(keuze.doelBpm) else null,
                luisterwijze = luisterwijze(),
            ),
        )
    }

    /** Alleen de zwakke maat, langzamer, tot de gebruiker stopt. */
    fun oefenStukje(stukje: Oefenstukje) {
        val vorig = _keuze.value.vorigBpm ?: motor.eindrapport.value?.bpm ?: motor.stand.value.bpm
        motor.stop()
        _keuze.update { it.copy(stukje = stukje, vorigBpm = vorig) }
        motor.zetTempo(stukje.bpm)
        startPatroon()
    }

    fun heelPatroon() {
        motor.stop()
        motor.wisEindrapport()
        _keuze.value.vorigBpm?.let(motor::zetTempo)
        _keuze.update { it.copy(stukje = null, vorigBpm = null) }
    }

    fun startMetronoom() = motor.speel(Speelopdracht())

    /** Metronoom waarbij elke maat het andere akkoord aan de beurt is. */
    fun startWissels(a: Akkoord, b: Akkoord) = motor.speel(Speelopdracht(akkoorden = listOf(a, b)))
}
