package nl.gitaarapp

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableStateFlow
import nl.gitaarapp.audio.Opnemer
import nl.gitaarapp.audio.Speler
import nl.gitaarapp.audio.Uitgang
import nl.gitaarapp.audio.Verwerker
import nl.gitaarapp.audio.Weergave
import nl.gitaarapp.kern.geluid.SAMPLERATE
import nl.gitaarapp.kern.maat.Bron
import nl.gitaarapp.kern.maat.Klok
import nl.gitaarapp.opslag.Bewaarplaats
import nl.gitaarapp.opslag.Logboekdatabase
import kotlin.math.max

/** De echte app met nagebootst geluid. De onderdelen ontstaan pas als een test ze gebruikt. */
class Proefapplicatie : GitaarApplicatie() {
    val geluid = Nabootsing()
    val uitgang = MutableStateFlow(Uitgang.LUIDSPREKER)
    var microfoonMag = true

    override fun maakOnderdelen(): Onderdelen {
        val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
        return Onderdelen(this, scope, Bewaarplaats.open(this, Logboekdatabase.open(this), scope), geluid, geluid, uitgang, { microfoonMag })
    }
}

/**
 * Luidspreker en microfoon op één nagebootste tijdlijn. [draai] laat de tijd lopen; wat er speelt
 * komt in [gespeeld], en [microfoon] bepaalt per frame op die tijdlijn wat er te horen is.
 */
class Nabootsing : Speler, Opnemer {
    /** Verstreken frames sinds het begin van de test. */
    var nu = 0L
        private set
    val nuNs: Long get() = ns(nu)

    /** Alles wat uit de luidspreker kwam, op de tijdlijn van de test. */
    val gespeeld = HashMap<Long, Float>()
    var microfoon: (frame: Long) -> Float = { 0f }
    var magGeluid = true
    val speelt: Boolean get() = spelend != null
    val neemtOp: Boolean get() = opname != null

    private class Spelend(val bron: Bron, val begin: Long, val bijEinde: (Boolean) -> Unit) { val klok = Klok(SAMPLERATE) }
    private class Opname(val begin: Long, val ontvang: Verwerker) { val klok = Klok(SAMPLERATE) }

    private var spelend: Spelend? = null
    private var opname: Opname? = null

    private fun ns(frame: Long) = frame * 1_000_000_000L / SAMPLERATE + 5_000_000_000L

    /** Frame op de testtijdlijn waarop sample 0 van de bron klonk. */
    var laatsteStart = 0L
        private set

    override fun speel(bron: Bron, bijEinde: (Boolean) -> Unit): Weergave? {
        if (!magGeluid) return null
        val nieuw = Spelend(bron, nu, bijEinde).also { it.klok.werkBij(0, ns(nu)) }
        spelend = nieuw
        laatsteStart = nu
        return object : Weergave {
            override val klok = nieuw.klok
            override fun stop() {
                if (spelend === nieuw) spelend = null
            }
        }
    }

    override val klok: Klok get() = opname?.klok ?: Klok(SAMPLERATE)

    override fun start(bijFout: () -> Unit, ontvang: Verwerker) {
        opname = Opname(nu, ontvang).also { it.klok.werkBij(0, ns(nu)) }
    }

    override fun stop() {
        opname = null
    }

    fun onderbreek() {
        val s = spelend ?: return
        spelend = null
        s.bijEinde(true)
    }

    /** [naElkBlok] is er om de hoofdthread van de test bij te laten komen. */
    fun draai(seconden: Double, naElkBlok: () -> Unit) {
        val einde = nu + (seconden * SAMPLERATE).toLong()
        val blok = FloatArray(BLOK)
        while (nu < einde) {
            spelend?.let { s ->
                val meer = s.bron.render(blok, BLOK)
                for (i in 0 until BLOK) if (blok[i] != 0f) gespeeld[nu + i] = blok[i]
                if (!meer && spelend === s) {
                    spelend = null
                    s.bijEinde(false)
                }
            }
            opname?.let { o -> o.ontvang(FloatArray(BLOK) { microfoon(nu + it) }, BLOK, nu - o.begin) }
            nu += BLOK
            naElkBlok()
        }
    }

    /** Eerste geluid uit de luidspreker vanaf [frame]. */
    fun eersteGeluid(frame: Long): Long = gespeeld.keys.filter { it >= max(frame, 0) }.min()

    private companion object {
        const val BLOK = 480
    }
}
