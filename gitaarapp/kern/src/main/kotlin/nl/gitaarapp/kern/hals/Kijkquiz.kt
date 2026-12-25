package nl.gitaarapp.kern.hals

import kotlin.random.Random

data class Quizvraag(val vorm: Drieklankvorm, val antwoorden: List<String>) {
    val goedeAntwoord: String get() = vorm.drieklank.naam
}

/**
 * Kiest quizvragen. Een drieklank die fout ging krijgt meer gewicht en komt dus vaker terug;
 * een goed antwoord haalt er weer gewicht af.
 */
class Quizbak(
    private val vormen: List<Drieklankvorm>,
    fouten: Map<String, Int> = emptyMap(),
    private val toeval: Random = Random.Default,
) {
    private val fouten = fouten.toMutableMap()
    private var vorige: Drieklankvorm? = null

    init {
        require(vormen.isNotEmpty())
    }

    val stand: Map<String, Int> get() = fouten.toMap()

    fun gewicht(naam: String): Int = 1 + 3 * (fouten[naam] ?: 0)

    fun volgende(): Quizvraag {
        val keuze = vormen.filter { it != vorige }.ifEmpty { vormen }
        // Per drieklank wegen, zodat een drieklank met veel vormen niet vanzelf vaker komt.
        val perNaam = keuze.groupBy { it.drieklank.naam }
        val namen = perNaam.keys.toList()
        var lot = toeval.nextInt(namen.sumOf(::gewicht))
        val naam = namen.first { lot -= gewicht(it); lot < 0 }
        val vorm = perNaam.getValue(naam).random(toeval)
        vorige = vorm
        return Quizvraag(vorm, antwoorden(vorm.drieklank))
    }

    fun verwerk(drieklank: Drieklank, goed: Boolean) {
        val nu = fouten[drieklank.naam] ?: 0
        val nieuw = if (goed) (nu - 1).coerceAtLeast(0) else (nu + 1).coerceAtMost(MAX_FOUTEN)
        if (nieuw == 0) fouten.remove(drieklank.naam) else fouten[drieklank.naam] = nieuw
    }

    /** Altijd de majeur/mineur-tegenhanger erbij: dat is het verschil dat je moet leren zien. */
    private fun antwoorden(goed: Drieklank): List<String> {
        val tegenhanger = goed.copy(mineur = !goed.mineur).naam
        val overig = (0..11).flatMap { listOf(Drieklank(it, false), Drieklank(it, true)) }
            .map { it.naam }
            .filter { it != goed.naam && it != tegenhanger }
            .shuffled(toeval)
            .take(2)
        return (overig + goed.naam + tegenhanger).shuffled(toeval)
    }

    private companion object {
        const val MAX_FOUTEN = 5
    }
}
