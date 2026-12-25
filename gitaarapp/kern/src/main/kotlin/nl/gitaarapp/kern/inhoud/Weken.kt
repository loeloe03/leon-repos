package nl.gitaarapp.kern.inhoud

import nl.gitaarapp.kern.hals.Snarengroep

data class Week(
    val nr: Int,
    val titel: String,
    val patroonNr: Int,
    val schema: Akkoordschema,
    val startBpm: Int,
    val doelBpm: Int,
    val wissel: Pair<Akkoord, Akkoord>,
    val drieklank: String,
    val drieklankSnaren: Snarengroep,
    val waarom: String,
    val drieklankTaak: String,
    val muziekOpdracht: String,
) {
    val patroon: Patroon get() = Patronen.van(patroonNr)
}

object Weken {
    private val HOOG = Snarengroep.HOOG
    private val MIDDEN = Snarengroep.MIDDEN

    val alle: List<Week> = listOf(
        week(
            1, "Je duim wordt de motor", 1, "Am E", 60, 84, "Am", "E", "Am", HOOG,
            "Een duim die vanzelf doorloopt is de basis van deze stijl. Leg je plectrum weg.",
            "Speel Am in drie vormen op snaar 3, 2 en 1.",
            "Speel een liedje dat je kent met alleen duimslagen.",
        ),
        week(
            2, "Duim en vinger tegelijk", 2, "C G Am Em", 60, 84, "C", "G", "C", HOOG,
            "Je leert knijpen zonder dat de duim stilvalt.",
            "Speel C in drie vormen en zeg waar de grondtoon ligt.",
            "Knijp op tel 1 bij elk akkoord van een bekend liedje.",
        ),
        week(
            3, "Elke vinger een eigen snaar", 3, "Am G C E", 56, 80, "G", "C", "G", HOOG,
            "Vaste vingers maken snelheid later makkelijk.",
            "Speel G in drie vormen, omhoog en weer terug.",
            "Speel het patroon heel zacht en daarna vol. Hoor het verschil.",
        ),
        week(
            4, "Je eerste echte Travis", 4, "C G", 50, 72, "Am", "Em", "Em", HOOG,
            "De vingers komen nu tussen de duimslagen.",
            "Speel Em in drie vormen. Wissel daarna met G.",
            "Zeg een zin hardop terwijl je duim doorloopt.",
        ),
        week(
            5, "Knijpen in de rol", 5, "C G Am Em", 52, 76, "G", "D", "D", HOOG,
            "Dezelfde Travis, nu met accent op tel 1.",
            "Speel D in drie vormen en doe vijf quizvragen.",
            "Bedenk een intro van vier maten.",
        ),
        week(
            6, "Acht noten zonder gat", 6, "G D Em C", 54, 80, "Em", "C", "Am", MIDDEN,
            "Een gelijkmatige stroom, zonder spanning in je hand.",
            "Nieuwe snaren: Am op 4, 3 en 2.",
            "Laat elke tweede maat een vinger weg. Stilte is ook muziek.",
        ),
        week(
            7, "F hoort er ook bij", 6, "Am G F E", 48, 72, "F", "E", "F", MIDDEN,
            "Een lastige greep in een bekende dalende reeks.",
            "Speel F in drie vormen op 4, 3 en 2.",
            "Herhaal de reeks en verander elke ronde één ding.",
        ),
        week(
            8, "De rol van drie", 7, "Am", 56, 88, "Dm", "Am", "Dm", MIDDEN,
            "Duim, wijs, middel: hiermee klinken korte loopjes vloeiend.",
            "Rol p-i-m over de drie vormen van Dm.",
            "Rol door één akkoord en verschuif de vorm op je gehoor.",
        ),
        week(
            9, "De klauw", 8, "Am G F E", 60, 92, "G", "F", "G", MIDDEN,
            "Korte, droge akkoorden met een tik ertussen geven de drive.",
            "Speel G en F met drieklanken in plaats van open grepen.",
            "Speel om de beurt twee maten klauw en twee maten stilte.",
        ),
        week(
            10, "Zingen boven de bas", 9, "C G Am Em", 52, 78, "C", "Am", "C", HOOG,
            "Je speelt nu twee stemmen tegelijk.",
            "Zoek van C naar Am de kortste weg op de hals.",
            "Neurie een melodie van vier noten en zoek hem op.",
        ),
        week(
            11, "Vraag en antwoord", 10, "G D Em C", 60, 88, "D", "Em", "Em", MIDDEN,
            "Dubbelgrepen antwoorden op de duim, zoals een tweede gitarist.",
            "Verbind Em, D en C met drieklanken op 4, 3 en 2.",
            "Speel twee maten begeleiding en twee maten antwoord.",
        ),
        week(
            12, "Alles samen", 5, "Am G F E", 60, 90, "F", "E", "Am", MIDDEN,
            "Je maakt één stuk van een minuut en neemt het op.",
            "Speel Am, G, F en E met drieklanken dicht bij elkaar.",
            "Maak een stuk van een minuut, neem het op en noteer één verbeterpunt.",
        ),
    )

    fun van(nr: Int): Week = alle.first { it.nr == nr }

    private fun week(
        nr: Int, titel: String, patroon: Int, akkoorden: String, start: Int, doel: Int,
        wisselA: String, wisselB: String, drieklank: String, snaren: Snarengroep,
        waarom: String, taak: String, muziek: String,
    ) = Week(
        nr, titel, patroon, Akkoordschema.van(akkoorden), start, doel,
        Akkoorden.van(wisselA) to Akkoorden.van(wisselB), drieklank, snaren, waarom, taak, muziek,
    )
}
