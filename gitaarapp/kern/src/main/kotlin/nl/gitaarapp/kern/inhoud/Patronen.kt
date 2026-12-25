package nl.gitaarapp.kern.inhoud

enum class Vinger(val teken: String, val naam: String) {
    DUIM("p", "duim"),
    WIJS("i", "wijsvinger"),
    MIDDEL("m", "middelvinger"),
    TIK("x", "demptik"),
}

/** Waar een vinger heen gaat: een duimsnaar van het akkoord of een vaste snaar. */
sealed interface Doel {
    data object B1 : Doel
    data object B2 : Doel
    data class Vast(val snaar: Int) : Doel
}

data class Pluk(val vinger: Vinger, val doel: Doel) {
    fun snaar(akkoord: Akkoord): Int = when (doel) {
        Doel.B1 -> akkoord.b1
        Doel.B2 -> akkoord.b2
        is Doel.Vast -> doel.snaar
    }
}

/** Eén van de acht stappen in een maat. Een demptik heeft geen plukken. */
data class Stap(val index: Int, val plukken: List<Pluk>, val demptik: Boolean = false) {
    val tel: String get() = telnaam(index)

    companion object {
        /** 0 -> "1", 1 -> "1-en", 5 -> "3-en". */
        fun telnaam(index: Int): String = "${index / 2 + 1}" + if (index % 2 == 1) "-en" else ""
    }
}

data class Patroon(val nr: Int, val naam: String, val stappen: List<Stap>, val tip: String) {
    fun stap(index: Int): Stap? = stappen.firstOrNull { it.index == index }

    companion object {
        const val STAPPEN_PER_MAAT = 8

        /** Leest de notatie uit de beschrijving, bijvoorbeeld `0 p:B1+m:2, 2 x`. */
        fun lees(nr: Int, naam: String, notatie: String, tip: String): Patroon {
            val stappen = notatie.split(",").map { deel ->
                val (index, inhoud) = deel.trim().split(" ", limit = 2)
                if (inhoud == "x") {
                    Stap(index.toInt(), emptyList(), demptik = true)
                } else {
                    Stap(index.toInt(), inhoud.split("+").map(::leesPluk))
                }
            }
            require(stappen.map { it.index } == stappen.map { it.index }.sorted().distinct())
            require(stappen.all { it.index in 0 until STAPPEN_PER_MAAT })
            return Patroon(nr, naam, stappen, tip)
        }

        private fun leesPluk(tekst: String): Pluk {
            val (vinger, doel) = tekst.split(":")
            return Pluk(
                Vinger.entries.first { it.teken == vinger },
                when (doel) {
                    "B1" -> Doel.B1
                    "B2" -> Doel.B2
                    else -> Doel.Vast(doel.toInt())
                },
            )
        }
    }
}

object Patronen {
    val alle: List<Patroon> = listOf(
        Patroon.lees(
            1, "Alleen de duim", "0 p:B1, 2 p:B2, 4 p:B1, 6 p:B2",
            "Speel vier gelijke tellen en demp de bassnaren licht met je handpalm.",
        ),
        Patroon.lees(
            2, "Duim met knijp", "0 p:B1+m:2, 2 p:B2, 4 p:B1, 6 p:B2",
            "Duim en middelvinger knijpen samen op tel 1. De duim loopt daarna gewoon door.",
        ),
        Patroon.lees(
            3, "Vaste vingers", "0 p:B1, 1 i:3, 2 m:2, 3 i:3, 4 p:B2, 5 i:3, 6 m:2, 7 i:3",
            "Je wijsvinger blijft op snaar 3 en je middelvinger op snaar 2.",
        ),
        Patroon.lees(
            4, "Eerste Travis", "0 p:B1, 2 p:B2, 3 i:3, 4 p:B1, 5 m:2, 6 p:B2",
            "De vingers vallen tussen de duimslagen. Tel hardop: 1 en 2 en 3 en 4 en.",
        ),
        Patroon.lees(
            5, "Travis met knijp", "0 p:B1+m:2, 2 p:B2, 3 i:3, 4 p:B1, 5 m:2, 6 p:B2, 7 i:3",
            "Begin met een knijp en laat de rest rollen. Houd de duim even hard als de vingers.",
        ),
        Patroon.lees(
            6, "Doorlopende Travis", "0 p:B1, 1 m:2, 2 p:B2, 3 i:3, 4 p:B1, 5 m:2, 6 p:B2, 7 i:3",
            "Acht gelijke noten zonder gat. Ontspan je hand zodra je kracht gaat zetten.",
        ),
        Patroon.lees(
            7, "Rol p-i-m", "0 p:4, 1 i:3, 2 m:2, 3 p:4, 4 i:3, 5 m:2, 6 p:4, 7 i:3",
            "Groepjes van drie over een vierkwartsmaat. De eerste noot van elk groepje mag iets zwaarder.",
        ),
        Patroon.lees(
            8, "Klauw met tik", "0 p:4+i:3+m:2, 2 x, 3 p:4+i:3+m:2, 5 p:4+i:3+m:2, 6 x",
            "Pluk drie snaren tegelijk en laat je hand op de tik terugvallen op de snaren.",
        ),
        Patroon.lees(
            9, "Melodie boven de bas", "0 p:B1+m:1, 2 p:B2, 3 i:2, 4 p:B1, 5 m:1, 6 p:B2, 7 i:2",
            "Je vingers schuiven naar snaar 2 en 1. Laat de bovenste noten zingen, de bas blijft zacht.",
        ),
        Patroon.lees(
            10, "Dubbelgrepen", "0 p:B1, 2 i:3+m:2, 3 i:3+m:2, 4 p:B2, 6 i:3+m:2, 7 i:3+m:2",
            "Wijs- en middelvinger plukken samen, als één stem die op de duim antwoordt.",
        ),
    )

    fun van(nr: Int): Patroon = alle.first { it.nr == nr }
}
