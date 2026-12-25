package nl.gitaarapp.oefenen

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.filterNotNull
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import nl.gitaarapp.audio.Oefenmotor
import nl.gitaarapp.kern.inhoud.Week
import nl.gitaarapp.kern.inhoud.Weken
import nl.gitaarapp.kern.regels.BewaardeDag
import nl.gitaarapp.kern.regels.Bloksoort
import nl.gitaarapp.kern.regels.Dagsessie
import nl.gitaarapp.kern.regels.Gevoel
import nl.gitaarapp.kern.regels.Sessie
import nl.gitaarapp.kern.regels.Telling
import nl.gitaarapp.kern.regels.Temporegels
import nl.gitaarapp.kern.regels.Voorkeuren
import nl.gitaarapp.kern.regels.WISSEL_BPM
import nl.gitaarapp.opslag.Bewaarplaats

/** Wat de schermen over de dagsessie moeten weten, elke kwart seconde bijgewerkt als er een blok loopt. */
data class Dagstand(
    val sessie: Dagsessie = Dagsessie(),
    val resterendMs: Long = 0,
    val minuten: Int = 0,
    val totaalMs: Long = 0,
    /** Begin van deze sessie, of null als er nog niet geoefend is. */
    val begonnenOpMs: Long? = null,
    val week: Week = Weken.van(1),
    val telling: Telling = Telling(),
    /** Blok waarvan de tijd net om is. */
    val afgelopen: Bloksoort? = null,
)

/** Loopt de vier blokken van de dag langs, houdt de tijd bij en slaat de sessie op. */
class Sessiebeheer(
    private val motor: Oefenmotor,
    private val regie: Oefenregie,
    private val bewaarplaats: Bewaarplaats,
    private val scope: CoroutineScope,
    /** Loopt door in slaapstand en springt niet bij een andere tijdzone. */
    private val monotoonMs: () -> Long,
    private val wandklokMs: () -> Long = System::currentTimeMillis,
) {
    private var sessie = Dagsessie()
    private var begonnenOpMs: Long? = null
    private var weekNr: Int? = null
    private var telling = Telling()
    private var afgelopen: Bloksoort? = null
    private var loper: Job? = null
    private var schrijven: Job? = null

    private val _stand = MutableStateFlow(Dagstand())
    val stand: StateFlow<Dagstand> = _stand.asStateFlow()

    init {
        scope.launch {
            val dag = bewaarplaats.voorkeuren.filterNotNull().first().dag
            if (dag != null && begonnenOpMs == null) {
                sessie = dag.sessie()
                begonnenOpMs = dag.begonnenOpMs
                weekNr = dag.week
                telling = dag.telling
                toon()
            }
        }
        motor.bijAfloop = { oordelen ->
            if (sessie.actief == Bloksoort.PATROON) {
                telling += oordelen
                bewaarTussenstand()
                toon()
            }
        }
    }

    /** De week waarin deze sessie begon, ook als er intussen een andere gekozen is. */
    private val week: Week get() = weekNr?.let(Weken::van) ?: regie.week

    /** Zet het blok klaar en laat de tijd lopen. Het scherm erbij opent de navigatie. */
    fun begin(blok: Bloksoort) {
        motor.stop()
        motor.wisEindrapport()
        if (begonnenOpMs == null) {
            begonnenOpMs = wandklokMs()
            weekNr = regie.week.nr
        }
        afgelopen = null
        sessie = sessie.begin(blok, monotoonMs())
        val week = week
        when (blok) {
            Bloksoort.WISSELS -> {
                motor.zetTempo(WISSEL_BPM)
                regie.startWissels(week.wissel.first, week.wissel.second)
            }
            Bloksoort.PATROON -> {
                regie.kiesWeek(week)
                regie.startPatroon()
            }
            Bloksoort.DRIEKLANKEN, Bloksoort.MUZIEK -> motor.zetTempo(bewaarplaats.nu.tempo(week))
        }
        loop()
    }

    fun pauze() {
        if (!sessie.loopt) return
        motor.stop()
        sessie = sessie.pauze(monotoonMs())
        loper?.cancel()
        bewaarTussenstand()
        toon()
    }

    fun verder() {
        val blok = sessie.actief ?: return
        sessie = sessie.verder(monotoonMs())
        when (blok) {
            Bloksoort.WISSELS -> week.wissel.let { (a, b) -> regie.startWissels(a, b) }
            Bloksoort.PATROON -> regie.startPatroon()
            Bloksoort.DRIEKLANKEN, Bloksoort.MUZIEK -> Unit
        }
        loop()
    }

    /** Blok afronden, ook als er nog tijd over is. */
    fun klaar() = rondAf(tijdOm = false)

    private fun rondAf(tijdOm: Boolean) {
        val blok = sessie.actief ?: return
        // Eerst stoppen: daarbij komen de laatste oordelen nog bij dit blok.
        motor.stop()
        sessie = sessie.rondAf(monotoonMs())
        loper?.cancel()
        afgelopen = blok
        bewaarTussenstand()
        toon()
        // Na de wissels op 60 bpm weer terug naar het tempo van de week.
        if (blok == Bloksoort.WISSELS) motor.zetTempo(bewaarplaats.nu.tempo(week))
        if (tijdOm) motor.laatHoren(SLOTAKKOORD)
    }

    fun wisAfgelopen() {
        afgelopen = null
        toon()
    }

    private fun loop() {
        toon()
        bewaarTussenstand()
        loper?.cancel()
        loper = scope.launch {
            var beurt = 0
            while (true) {
                // Alleen voor de resterende tijd in beeld en het einde van een blok, niet voor de maat.
                delay(250)
                if (sessie.resterend(monotoonMs()) <= 0) {
                    scope.launch { rondAf(tijdOm = true) }
                    return@launch
                }
                toon()
                if (++beurt % 120 == 0) bewaarTussenstand()
            }
        }
    }

    private fun toon() {
        val nu = monotoonMs()
        _stand.value = Dagstand(
            sessie, sessie.resterend(nu), sessie.minuten(nu), sessie.totaalMs(nu), begonnenOpMs, week, telling, afgelopen,
        )
    }

    private fun bewaarTussenstand() {
        val begonnen = begonnenOpMs
        val gepauzeerd = sessie.pauze(monotoonMs())
        val dag = begonnen?.let { BewaardeDag(it, week.nr, gepauzeerd.geoefendMs, gepauzeerd.klaar, gepauzeerd.actief, telling) }
        schrijf { it.copy(dag = dag) }
    }

    /** Op volgorde: een oude tussenstand mag een net opgeslagen sessie nooit terughalen. */
    private fun schrijf(verandering: (Voorkeuren) -> Voorkeuren): Job {
        val vorige = schrijven
        return scope.launch {
            vorige?.join()
            bewaarplaats.wijzig(verandering)
        }.also { schrijven = it }
    }

    /** Slaat de sessie op en geeft het tempo voor de volgende keer. */
    suspend fun bewaar(gevoel: Gevoel, notitie: String): Opgeslagen {
        pauze()
        motor.stop()
        val week = week
        val bpm = bewaarplaats.nu.tempo(week)
        val rapport = telling.rapport()
        bewaarplaats.bewaar(
            Sessie(
                tijdMs = begonnenOpMs ?: wandklokMs(),
                week = week.nr,
                patroon = week.patroonNr,
                bpm = bpm,
                minuten = sessie.minuten(monotoonMs()),
                gevoel = gevoel,
                notitie = notitie.trim(),
                percentageGoed = rapport.percentageGoed,
                afwijkingMs = rapport.gemiddeldeAfwijkingMs,
                spreidingMs = rapport.spreidingMs,
                zwaksteStap = rapport.zwaksteStap,
                zwaksteAkkoord = rapport.zwaksteAkkoord,
            ),
        )
        val nieuw = Temporegels.naSessie(bpm, gevoel, week.doelBpm, rapport.percentageGoed)
        leeg()
        schrijf { it.copy(tempos = it.tempos + (week.nr to nieuw), dag = null) }.join()
        if (week == regie.week) {
            regie.kiesWeek(week)
            motor.zetTempo(nieuw)
        }
        return Opgeslagen(week, bpm, nieuw, rapport.percentageGoed)
    }

    /** Gooit de lopende sessie weg zonder iets in het logboek te zetten. */
    fun gooiWeg() {
        motor.stop()
        leeg()
        schrijf { it.copy(dag = null) }
    }

    private fun leeg() {
        loper?.cancel()
        sessie = Dagsessie()
        begonnenOpMs = null
        weekNr = null
        telling = Telling()
        afgelopen = null
        toon()
    }

    private companion object {
        /** Kort signaal als de tijd van een blok om is: E, B, E. */
        val SLOTAKKOORD = listOf(52, 59, 64)
    }
}

data class Opgeslagen(val week: Week, val oudBpm: Int, val nieuwBpm: Int, val percentageGoed: Double?)
