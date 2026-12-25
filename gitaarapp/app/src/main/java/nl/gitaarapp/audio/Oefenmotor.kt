package nl.gitaarapp.audio

import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import nl.gitaarapp.kern.geluid.Notenvoorraad
import nl.gitaarapp.kern.geluid.SAMPLERATE
import nl.gitaarapp.kern.inhoud.Akkoord
import nl.gitaarapp.kern.inhoud.Patroon
import nl.gitaarapp.kern.inhoud.Vinger
import nl.gitaarapp.kern.luisteren.Meeluisteraar
import nl.gitaarapp.kern.luisteren.NootOordeel
import nl.gitaarapp.kern.luisteren.Ronde
import nl.gitaarapp.kern.luisteren.Strengheid
import nl.gitaarapp.kern.maat.Bron
import nl.gitaarapp.kern.maat.Geluidskeuze
import nl.gitaarapp.kern.maat.LosseNoten
import nl.gitaarapp.kern.maat.Maatmotor
import nl.gitaarapp.kern.maat.Speelplan
import nl.gitaarapp.kern.regels.Rapport
import nl.gitaarapp.kern.regels.Temporegels
import nl.gitaarapp.kern.regels.Tempotrap
import nl.gitaarapp.kern.regels.Verbeteraar
import nl.gitaarapp.kern.regels.Verbeterpunt

/** Hoe er meegeluisterd wordt. Zonder koptelefoon speelt de gebruiker op beeld. */
data class Luisterwijze(val strengheid: Strengheid, val koptelefoon: Boolean, val vertragingMs: Double) {
    /** Op beeld spelen is minder precies, dus dan altijd de ruimste stand. */
    val toegepast: Strengheid get() = if (koptelefoon) strengheid else Strengheid.RUIM
}

data class Speelopdracht(
    /** Null is alleen een metronoom. */
    val patroon: Patroon? = null,
    val akkoorden: List<Akkoord> = emptyList(),
    val geluid: Geluidskeuze = Geluidskeuze.GITAAR_EN_TIK,
    val trap: Tempotrap? = null,
    val luisterwijze: Luisterwijze? = null,
) {
    val plan: Speelplan
        get() = if (luisterwijze == null) {
            Speelplan(patroon, akkoorden, geluid, aftellen = akkoorden.isNotEmpty(), trap = trap)
        } else {
            // De eigen gitaarklank zou de microfoon in de war brengen; de tik mag alleen in je oor.
            Speelplan(patroon, akkoorden, Geluidskeuze.ALLEEN_TIK, aftellen = true, tikNaAftellen = luisterwijze.koptelefoon)
        }
}

enum class Motorfase { STIL, IJKEN, SPEELT }

data class Motorstand(
    val fase: Motorfase = Motorfase.STIL,
    val bpm: Int = 60,
    val opdracht: Speelopdracht? = null,
) {
    val bezig: Boolean get() = fase != Motorfase.STIL
}

/** Wat er nu uit de luidspreker komt. [fractie] loopt van 0 tot 1 binnen de achtste. */
data class Speelpositie(val maat: Int, val stap: Int, val fractie: Double, val akkoord: Akkoord?) {
    val aftellen: Boolean get() = maat < 0
}

data class Nootplek(val stap: Int, val vinger: Vinger)

data class Eindrapport(val rapport: Rapport, val verbeterpunt: Verbeterpunt?, val bpm: Int)

/**
 * Voegt maat, geluid en luisteren samen en houdt bij wat de schermen moeten tonen.
 * Alle functies zijn voor de hoofdthread, behalve waar anders staat.
 */
class Oefenmotor(
    private val speler: Speler,
    private val luisterpost: Luisterpost,
    private val scope: CoroutineScope,
    private val werk: CoroutineDispatcher,
    private val nanoTijd: () -> Long = System::nanoTime,
) {
    val voorraad = Notenvoorraad()

    private val _stand = MutableStateFlow(Motorstand())
    val stand: StateFlow<Motorstand> = _stand.asStateFlow()

    private val _oordelen = MutableStateFlow<Map<Nootplek, NootOordeel>>(emptyMap())

    /** Het laatste oordeel per noot van het patroon. */
    val oordelen: StateFlow<Map<Nootplek, NootOordeel>> = _oordelen.asStateFlow()

    private val _ronde = MutableStateFlow<Ronde?>(null)
    val ronde: StateFlow<Ronde?> = _ronde.asStateFlow()

    private val _eindrapport = MutableStateFlow<Eindrapport?>(null)
    val eindrapport: StateFlow<Eindrapport?> = _eindrapport.asStateFlow()

    private val _melding = MutableStateFlow<String?>(null)
    val melding: StateFlow<String?> = _melding.asStateFlow()

    /** Krijgt na afloop alle oordelen van een beluisterde beurt, voor de dagsessie. */
    var bijAfloop: (List<NootOordeel>) -> Unit = {}

    /** Krijgt tijdens het luisteren hetzelfde geluid mee, alleen voor testopnames. Op de opnamethread. */
    @Volatile
    var meeschrijver: Verwerker? = null

    private class Beurt(val maat: Maatmotor, val weergave: Weergave) {
        @Volatile
        var meeluisteraar: Meeluisteraar? = null
        var naarMicrofoon: (Long) -> Long? = { null }
    }

    @Volatile
    private var beurt: Beurt? = null
    private var losseNoten: Weergave? = null
    private var start: Job? = null
    private var volgTempo: Job? = null

    fun speel(opdracht: Speelopdracht) {
        stop()
        _eindrapport.value = null
        _melding.value = null
        val wijze = opdracht.luisterwijze
        if (wijze == null) {
            _stand.update { it.copy(fase = Motorfase.SPEELT, opdracht = opdracht) }
            start = scope.launch {
                withContext(werk) { voorraad.bereidVoor(opdracht.plan.noten()) }
                begin(opdracht)
            }
            return
        }
        _stand.update { it.copy(fase = Motorfase.IJKEN, opdracht = opdracht) }
        luisterpost.luister(bijFout = {
            stop()
            _melding.value = "De microfoon doet het niet. Misschien gebruikt een andere app hem."
        }) { ruisvloerDb ->
            val nu = begin(opdracht)
            if (nu == null) {
                { _, _, _ -> }
            } else {
                luistermee(nu, opdracht, wijze, ruisvloerDb)
            }
        }
    }

    private fun begin(opdracht: Speelopdracht): Beurt? {
        val maat = Maatmotor(opdracht.plan, _stand.value.bpm, voorraad)
        val weergave = speler.speel(maat) { onderbroken ->
            stop()
            if (onderbroken) _melding.value = "Gestopt, omdat het geluid werd onderbroken."
        }
        if (weergave == null) {
            stop()
            _melding.value = "Er kan nu geen geluid klinken. Is er een telefoongesprek bezig?"
            return null
        }
        _stand.update { it.copy(fase = Motorfase.SPEELT) }
        volgTempo = scope.launch {
            // Alleen voor het getal in beeld; de maat zelf komt uit de samples.
            while (isActive) {
                delay(100)
                _stand.update { if (it.bpm == maat.doelBpm) it else it.copy(bpm = maat.doelBpm) }
            }
        }
        return Beurt(maat, weergave).also { beurt = it }
    }

    private fun luistermee(nu: Beurt, opdracht: Speelopdracht, wijze: Luisterwijze, ruisvloerDb: Double): Verwerker {
        val meeluisteraar = Meeluisteraar(
            opdracht.plan, nu.maat.tijdlijn, SAMPLERATE, wijze.toegepast, ruisvloerDb,
            rondeMaten = opdracht.trap?.maten ?: RONDE_ZONDER_TRAP, trap = opdracht.trap,
        )
        nu.meeluisteraar = meeluisteraar
        val vertraging = (wijze.vertragingMs * SAMPLERATE / 1000).toLong()
        val speelklok = nu.weergave.klok
        fun naarMicrofoon(frame: Long): Long? {
            val klok = luisterpost.klok
            return if (klok.bekend && speelklok.bekend) klok.frame(speelklok.tijdNs(frame)) + vertraging else null
        }
        nu.naarMicrofoon = ::naarMicrofoon
        var eersteFrame = -1L
        // Vanaf hier op de opnamethread.
        return verwerk@{ samples, aantal, begin ->
            // De opname liep al tijdens de ijking; de meeluisteraar telt vanaf zijn eerste sample.
            if (eersteFrame < 0) eersteFrame = begin
            meeschrijver?.invoke(samples, aantal, begin)
            val update = meeluisteraar.verwerk(samples, aantal) { frame -> naarMicrofoon(frame)?.minus(eersteFrame) }
            if (beurt !== nu) return@verwerk
            if (update.oordelen.isNotEmpty()) {
                _oordelen.update { oud -> oud + update.oordelen.associateBy { Nootplek(it.stap, it.vinger) } }
            }
            update.ronde?.let { ronde ->
                _ronde.value = ronde
                // Als verschil, zodat een tempo dat je zelf intussen verzet niet terugspringt.
                val verschil = ronde.volgendeBpm - ronde.bpm
                if (verschil != 0) nu.maat.zetTempo(nu.maat.doelBpm + verschil)
            }
        }
    }

    fun stop() {
        start?.cancel()
        start = null
        volgTempo?.cancel()
        volgTempo = null
        losseNoten?.stop()
        losseNoten = null
        val oud = beurt
        beurt = null
        oud?.weergave?.stop()
        // Een scherm kan los van de motor luisteren, bijvoorbeeld de wisselteller bij de metronoom.
        if (_stand.value.opdracht?.luisterwijze != null) luisterpost.stop()
        val oordelen = oud?.meeluisteraar?.oordelen.orEmpty()
        if (oordelen.isNotEmpty()) {
            val bpm = _ronde.value?.bpm ?: _stand.value.bpm
            _eindrapport.value = Eindrapport(Rapport.van(oordelen), Verbeteraar.van(oordelen, bpm), bpm)
            bijAfloop(oordelen)
        }
        _oordelen.value = emptyMap()
        _ronde.value = null
        _stand.update { Motorstand(bpm = it.bpm) }
    }

    fun zetTempo(bpm: Int) {
        val nieuw = Temporegels.begrens(bpm)
        _stand.update { it.copy(bpm = nieuw) }
        beurt?.maat?.zetTempo(nieuw)
    }

    /** Waar de weergave nu is, volgens de tijdstempels van Android. Null als er niets klinkt. */
    fun positie(): Speelpositie? {
        val nu = beurt ?: return null
        if (!nu.weergave.klok.bekend) return null
        val frame = nu.weergave.klok.frame(nanoTijd() + BEELD_VERTRAGING_NS)
        val achtste = nu.maat.tijdlijn.op(frame) ?: return null
        val fractie = ((frame - achtste.frame) / achtste.lengte).coerceIn(0.0, 1.0)
        return Speelpositie(achtste.maat, achtste.stap, fractie, nu.maat.plan.akkoord(maxOf(achtste.maat, 0)))
    }

    /** Frame van de lopende opname waarop tel 1 van de eerste maat hoort te klinken, zodra dat bekend is. */
    fun eersteTelInOpname(): Long? {
        val nu = beurt ?: return null
        val telEen = nu.maat.tijdlijn.haal(Patroon.STAPPEN_PER_MAAT.toLong()) ?: return null
        return nu.naarMicrofoon(telEen.frame)
    }

    /** Laat een paar noten horen, bijvoorbeeld een drieklank. Stopt wat er speelde. */
    fun laatHoren(midis: List<Int>, tussenFrames: Int = SAMPLERATE / 12) = speelLos({ LosseNoten(midis, voorraad, tussenFrames) }, midis)

    private fun speelLos(maak: () -> Bron, midis: List<Int>) {
        stop()
        start = scope.launch {
            withContext(werk) { voorraad.bereidVoor(midis) }
            losseNoten = speler.speel(maak()) { losseNoten = null }
        }
    }

    fun wisMelding() {
        _melding.value = null
    }

    fun wisEindrapport() {
        _eindrapport.value = null
    }

    private companion object {
        const val RONDE_ZONDER_TRAP = 8

        /** Wat nu getekend wordt staat pas een beeldje later op het scherm. */
        const val BEELD_VERTRAGING_NS = 16_000_000L
    }
}
