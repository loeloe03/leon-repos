package nl.gitaarapp.kern.luisteren

import nl.gitaarapp.kern.hals.Drieklankvorm
import nl.gitaarapp.kern.inhoud.Akkoord
import nl.gitaarapp.kern.inhoud.Instrument
import nl.gitaarapp.kern.inhoud.Noot
import kotlin.math.abs

enum class Klinkt(val naam: String) {
    GOED("goed"),
    DOF("dof"),
    ANDERE_NOOT("andere noot"),
    ONZEKER("onzeker"),
}

/** [gehoord] is de naam van de noot die echt klonk, als die te bepalen was. */
data class Klankoordeel(val midi: Int, val klinkt: Klinkt, val gehoord: String? = null)

/** Gedeelde basis: buffer, aanslagen en noten meten rond een aanslag. */
abstract class Greepluisteraar(protected val samplerate: Int, ruisvloerDb: Double) {
    protected val buffer = Ringbuffer(samplerate * 6)
    private val aanslagen = Aanslagzoeker(samplerate, buffer)
    protected val meter = Nootmeter(samplerate, buffer)
    private var gezienTot = 0L

    init {
        aanslagen.ruisAmplitude = Math.pow(10.0, (ruisvloerDb - PatroonLuisteraar.RUIS_NAAR_BIN_DB) / 20)
        meter.bodemDb = ruisvloerDb - PatroonLuisteraar.RUIS_NAAR_BIN_DB + 6
    }

    protected fun ms(ms: Int): Long = ms.toLong() * samplerate / 1000

    protected fun ontvang(samples: FloatArray, aantal: Int) {
        buffer.voegToe(samples, aantal)
        aanslagen.werkBij()
    }

    /** Nieuwe aanslagen waarvan minstens [naloopMs] binnen is, op volgorde en elk één keer. */
    protected fun nieuweAanslagen(naloopMs: Int, minimaal: Double): List<Aanslag> {
        val tot = buffer.einde - ms(naloopMs)
        if (tot <= gezienTot) return emptyList()
        val uit = aanslagen.zoek(gezienTot, tot).filter { it.sterkte >= minimaal }
        gezienTot = tot + 1
        return uit
    }

    protected fun aanslagenTussen(van: Long, tot: Long): List<Aanslag> = aanslagen.zoek(van, tot)

    /**
     * Klinkt er een duidelijke noot die nieuw is? Vergelijkt [midi] met alles wat je op dezelfde
     * snaar per ongeluk had kunnen grijpen. Met [tegelijk] klinken er meer noten in dezelfde
     * aanslag: dan mag een misgreep op de snaar ernaast een goede noot niet verdacht maken.
     */
    protected fun beoordeel(midi: Int, samen: List<Int>, klinkend: List<Int>, tegelijk: Boolean = false): Klankoordeel {
        val meting = meter.meet(midi, samen, klinkend)
        val rivaal = (-5..5).filter { it != 0 && midi + it !in samen }
            .map { meter.meet(midi + it, samen, klinkend) }
            .filter { it.bewijs >= PatroonLuisteraar.DUIDELIJK }
            .map { it to it.voorsprongOp(meting) }
            // Wie overtuigt telt; bij meerdere overtuigende buren wint de noot die zelf het sterkst is.
            .maxWithOrNull(compareBy({ minOf(it.second, PatroonLuisteraar.ANDERE_VANAF_DB) }, { it.first.gemiddeldDb }))
        val bewijs = if (meting.eigen.isEmpty()) meting.bewijsAlles else meting.bewijs
        val klinktZelf = tegelijk && bewijs >= PatroonLuisteraar.DUIDELIJK && (rivaal?.second ?: 0.0) < RUIM_STERKER_DB
        // Vanuit stilte stijgt alles, ook lekkage. Wat ver onder de rest blijft is geen gespeelde noot.
        val relatief = if (tegelijk) meter.relatiefDb(meting) else 0.0
        return when {
            relatief < VEEL_TE_ZACHT_DB && (rivaal == null || rivaal.second < PatroonLuisteraar.ANDERE_VANAF_DB) -> Klankoordeel(midi, Klinkt.DOF)
            relatief < PatroonLuisteraar.TE_ZACHT_DB - 6 && klinktZelf -> Klankoordeel(midi, Klinkt.ONZEKER)
            klinktZelf -> Klankoordeel(midi, Klinkt.GOED, Noot.naam(midi))
            rivaal != null && rivaal.second >= PatroonLuisteraar.ANDERE_VANAF_DB ->
                Klankoordeel(midi, Klinkt.ANDERE_NOOT, Noot.naam(rivaal.first.midi))
            rivaal != null && rivaal.second >= PatroonLuisteraar.TWIJFEL_VANAF_DB -> Klankoordeel(midi, Klinkt.ONZEKER)
            bewijs >= PatroonLuisteraar.DUIDELIJK && meting.sterksteStijging >= MINIMALE_STIJGING_DB ->
                Klankoordeel(midi, Klinkt.GOED, Noot.naam(midi))
            bewijs >= PatroonLuisteraar.AFWEZIG -> Klankoordeel(midi, Klinkt.ONZEKER)
            else -> Klankoordeel(midi, Klinkt.DOF)
        }
    }

    private companion object {
        /** Zweving van oude snaren geeft een paar dB; een echte aanslag veel meer. */
        const val MINIMALE_STIJGING_DB = 6.0
        const val RUIM_STERKER_DB = 9.0
        const val VEEL_TE_ZACHT_DB = -27.0
    }
}

/** De gebruiker slaat de snaren van een akkoord één voor één aan, van laag naar hoog. */
class Akkoordcheck(
    val akkoord: Akkoord,
    samplerate: Int,
    ruisvloerDb: Double,
    private val instrument: Instrument = Instrument.AKOESTISCH,
) : Greepluisteraar(samplerate, ruisvloerDb) {
    data class Snaaruitslag(val snaar: Int, val oordeel: Klankoordeel)

    private val teDoen = ArrayDeque(akkoord.snaren)
    private val geweest = mutableListOf<Int>()
    private var vorige = -samplerate.toLong()

    val huidigeSnaar: Int? get() = teDoen.firstOrNull()

    fun voegToe(samples: FloatArray, aantal: Int = samples.size): List<Snaaruitslag> {
        ontvang(samples, aantal)
        val uit = mutableListOf<Snaaruitslag>()
        for (aanslag in nieuweAanslagen(NALOOP_MS, MINIMALE_STERKTE)) {
            if (aanslag.frame - vorige < ms(TUSSEN_MS)) continue
            val snaar = teDoen.firstOrNull() ?: break
            vorige = aanslag.frame
            teDoen.removeFirst()
            uit += Snaaruitslag(snaar, beoordeelSnaar(snaar, aanslag.frame))
            geweest += akkoord.midi(snaar, instrument)!!
        }
        return uit
    }

    private fun beoordeelSnaar(snaar: Int, frame: Long): Klankoordeel {
        val midi = akkoord.midi(snaar, instrument)!!
        // Later meten dan bij een patroon: een doffe snaar geeft wel een tik, maar klinkt niet door.
        meter.richt(frame, Long.MAX_VALUE, beginMs = DOORKLINK_MS)
        val oordeel = beoordeel(midi, emptyList(), geweest)
        if (oordeel.klinkt != Klinkt.GOED) return oordeel
        // Boventonen die een eerdere snaar ook heeft zweven na. Is er buiten die boventonen niets
        // te horen, dan is "goed" niet te bewijzen.
        val los = meter.meet(midi, geweest, geweest)
        val alleenNagalm = los.eigen.size >= 2 && los.bewijs < PatroonLuisteraar.AANWEZIG
        return if (alleenNagalm) Klankoordeel(midi, Klinkt.ONZEKER) else oordeel
    }

    private companion object {
        const val DOORKLINK_MS = 110.0
        const val NALOOP_MS = 290
        const val TUSSEN_MS = 220
        const val MINIMALE_STERKTE = 0.02
    }
}

/** Beoordeelt één aanslag over alle snaren tegelijk. */
class Aanslagcheck(
    private val akkoord: Akkoord,
    samplerate: Int,
    ruisvloerDb: Double,
    private val instrument: Instrument = Instrument.AKOESTISCH,
) : Greepluisteraar(samplerate, ruisvloerDb) {
    /** Per snaar van laag naar hoog, of null zolang er niet is aangeslagen. */
    fun voegToe(samples: FloatArray, aantal: Int = samples.size): List<Akkoordcheck.Snaaruitslag>? {
        ontvang(samples, aantal)
        val aanslag = nieuweAanslagen(NALOOP_MS, 0.05).firstOrNull() ?: return null
        meter.richt(aanslag.frame, Long.MAX_VALUE, beginMs = NA_AANSLAG_MS)
        val noten = akkoord.snaren.associateWith { akkoord.midi(it, instrument)!! }
        return noten.map { (snaar, midi) ->
            val anderen = noten.values - midi
            val meting = meter.meet(midi, anderen, emptyList())
            val klinkt = when {
                // Alles overlapt met andere snaren: dan valt er niets eerlijks over te zeggen.
                meting.eigen.isEmpty() -> Klinkt.ONZEKER
                meting.bewijs >= PatroonLuisteraar.DUIDELIJK -> Klinkt.GOED
                meting.eigen.size >= 2 && meting.bewijs < PatroonLuisteraar.AFWEZIG -> Klinkt.DOF
                else -> Klinkt.ONZEKER
            }
            Akkoordcheck.Snaaruitslag(snaar, Klankoordeel(midi, klinkt))
        }
    }

    private companion object {
        const val NA_AANSLAG_MS = 90.0
        const val NALOOP_MS = 270
    }
}

/** Telt schone wissels tussen twee akkoorden. Een wissel telt als het andere akkoord helder klinkt. */
class Wisselteller(
    private val a: Akkoord,
    private val b: Akkoord,
    samplerate: Int,
    ruisvloerDb: Double,
    private val instrument: Instrument = Instrument.AKOESTISCH,
) : Greepluisteraar(samplerate, ruisvloerDb) {
    private var laatste: Akkoord? = null
    private var vorige = -samplerate.toLong()

    var schoon = 0
        private set

    /** Het akkoord dat het laatst schoon klonk. */
    val huidig: Akkoord? get() = laatste

    fun voegToe(samples: FloatArray, aantal: Int = samples.size) {
        ontvang(samples, aantal)
        for (aanslag in nieuweAanslagen(270, 0.05)) {
            if (aanslag.frame - vorige < ms(300)) continue
            meter.richt(aanslag.frame, Long.MAX_VALUE, beginMs = 90.0)
            val scoreA = score(a, b)
            val scoreB = score(b, a)
            val beste = if (scoreA >= scoreB) a else b
            val herkend = maxOf(scoreA, scoreB) >= HERKEND && abs(scoreA - scoreB) >= VERSCHIL
            if (!herkend) continue
            // Pas hier, zodat een metronoomtik vlak voor de aanslag die aanslag niet wegdrukt.
            vorige = aanslag.frame
            if (doffeSnaren(beste) > 0) continue
            if (laatste != null && laatste != beste) schoon++
            laatste = beste
        }
    }

    /** Deel van de meetbare snaren dat klinkt; noten die het andere akkoord niet heeft tellen dubbel. */
    private fun score(akkoord: Akkoord, ander: Akkoord): Double {
        val noten = akkoord.snaren.map { akkoord.midi(it, instrument)!! }
        val anderen = ander.snaren.map { ander.midi(it, instrument)!! }
        var som = 0.0
        var gewicht = 0.0
        for (midi in noten) {
            val meting = meter.meet(midi, noten - midi, emptyList())
            if (meting.eigen.isEmpty()) continue
            val g = if (midi in anderen) 1.0 else 2.0
            som += g * meting.helderheid
            gewicht += g
        }
        return if (gewicht == 0.0) 0.0 else som / gewicht
    }

    /** Snaren die zeker niet klonken. Hoge snaren die in de boventonen van de bas verdwijnen tellen niet mee. */
    private fun doffeSnaren(akkoord: Akkoord): Int {
        val noten = akkoord.snaren.map { akkoord.midi(it, instrument)!! }
        return noten.count { midi -> meter.meet(midi, noten - midi, emptyList()).let { it.eigen.size >= 2 && it.helderheid < ZEKER_DOF } }
    }

    private companion object {
        const val HERKEND = 0.65
        const val VERSCHIL = 0.08
        const val ZEKER_DOF = 0.1
    }
}

/** Controleert of de noten van een drieklank klonken, tegelijk of na elkaar gespeeld. */
class Drieklankluisteraar(
    private val noten: List<Int>,
    samplerate: Int,
    ruisvloerDb: Double,
) : Greepluisteraar(samplerate, ruisvloerDb) {
    private val gevonden = mutableListOf<Aanslag>()

    /** Per noot de sterkste grondtoon in dB (hoogstens 0). Bekend zodra er een uitslag is. */
    var grondtonenDb: List<Double> = noten.map { STIL_DB }
        private set

    /** Null zolang de gebruiker nog niet (uit)gespeeld heeft. */
    fun voegToe(samples: FloatArray, aantal: Int = samples.size): List<Klankoordeel>? {
        ontvang(samples, aantal)
        gevonden += nieuweAanslagen(NALOOP_MS, 0.03)
        val eerste = gevonden.firstOrNull() ?: return null
        val rust = buffer.einde - gevonden.last().frame > ms(RUST_MS)
        val vol = buffer.einde - eerste.frame > ms(MAXIMAAL_MS)
        return if (rust || vol) uitslag() else null
    }

    private fun uitslag(): List<Klankoordeel> {
        val perAanslag = gevonden.mapIndexed { i, aanslag ->
            meter.richt(aanslag.frame, gevonden.getOrNull(i + 1)?.frame ?: Long.MAX_VALUE, beginMs = 25.0)
            grondtonenDb = noten.zip(grondtonenDb) { midi, eerder -> meter.grondtoonDb(midi).coerceIn(eerder, 0.0) }
            noten.map { midi ->
                // Na elkaar gespeeld is de rest nog niet of al niet meer nieuw; tegelijk juist wel.
                val anderen = (noten - midi).filter { meter.meet(it, emptyList(), emptyList()).bewijs >= PatroonLuisteraar.AANWEZIG }
                val oordeel = beoordeel(midi, anderen, emptyList(), tegelijk = true)
                val octaafMis = oordeel.klinkt == Klinkt.GOED && (meter.zonderGrondtoon(midi) || midi - 12 !in noten && meter.octaafLager(midi))
                if (octaafMis) Klankoordeel(midi, Klinkt.ONZEKER) else oordeel
            }
        }
        return noten.indices.map { n ->
            val reeks = perAanslag.map { it[n] }
            reeks.firstOrNull { it.klinkt == Klinkt.GOED }
                ?: reeks.firstOrNull { it.klinkt == Klinkt.ONZEKER }
                ?: reeks.lastOrNull { it.klinkt == Klinkt.ANDERE_NOOT && Noot.toonklasse(it.gehoord!!) !in noten.map { m -> m % 12 } }
                ?: Klankoordeel(noten[n], Klinkt.DOF)
        }
    }

    private companion object {
        const val NALOOP_MS = 220
        const val RUST_MS = 900
        const val MAXIMAAL_MS = 3_500
        const val STIL_DB = -30.0
    }
}

/** Uitslag van de speelquiz: de vorm die het best past bij wat er klonk, met een oordeel per noot. */
data class Drieklankuitslag(val vorm: Drieklankvorm, val noten: List<Klankoordeel>) {
    val goed: Boolean get() = noten.all { it.klinkt == Klinkt.GOED }

    /** Niets zeker mis, maar ook niet alles zeker goed. */
    val twijfel: Boolean get() = !goed && noten.all { it.klinkt == Klinkt.GOED || it.klinkt == Klinkt.ONZEKER }
}

/** De app noemt een drieklank; elke vorm daarvan op de gevraagde snaren telt. */
class Drieklankquiz(private val vormen: List<Drieklankvorm>, samplerate: Int, ruisvloerDb: Double) {
    private val luisteraars = vormen.map { Drieklankluisteraar(it.noten, samplerate, ruisvloerDb) }

    fun voegToe(samples: FloatArray, aantal: Int = samples.size): Drieklankuitslag? {
        val uit = luisteraars.map { it.voegToe(samples, aantal) }
        if (uit.any { it == null }) return null
        // Vormen van één drieklank delen noten. De grondtonen geven de doorslag welke er klonk.
        return vormen.indices
            .maxBy { i -> uit[i]!!.sumOf { punten(it.klinkt) } + luisteraars[i].grondtonenDb.sum() / DB_PER_PUNT }
            .let { Drieklankuitslag(vormen[it], uit[it]!!) }
    }

    private fun punten(klinkt: Klinkt): Int = when (klinkt) {
        Klinkt.GOED -> 4
        Klinkt.ONZEKER -> 2
        Klinkt.ANDERE_NOOT, Klinkt.DOF -> 0
    }

    private companion object {
        const val DB_PER_PUNT = 10.0
    }
}
