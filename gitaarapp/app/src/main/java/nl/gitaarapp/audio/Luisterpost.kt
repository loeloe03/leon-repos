package nl.gitaarapp.audio

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import nl.gitaarapp.kern.geluid.SAMPLERATE
import nl.gitaarapp.kern.luisteren.IjkFase
import nl.gitaarapp.kern.luisteren.Sessieijking
import nl.gitaarapp.kern.maat.Klok

/**
 * Eén plek voor alles wat luistert. Doet de eerste keer na het openen van de app de korte ijking
 * (stilte, dan één noot) en geeft daarna het geluid door. Aanroepen vanaf de hoofdthread.
 */
class Luisterpost(private val opnemer: Opnemer, private val scope: CoroutineScope) {
    private val _ijking = MutableStateFlow<IjkFase?>(null)

    /** De stap van de ijking waar de gebruiker nu iets voor moet doen, of null als er geen loopt. */
    val ijking: StateFlow<IjkFase?> = _ijking.asStateFlow()

    private val _fout = MutableStateFlow(false)

    /** De microfoon kon niet open of viel weg. */
    val fout: StateFlow<Boolean> = _fout.asStateFlow()

    private val _luistert = MutableStateFlow(false)

    /** De microfoon staat open. */
    val luistert: StateFlow<Boolean> = _luistert.asStateFlow()

    private var ruisvloerDb: Double? = null
    private var beurt = 0
    private var slaOver: (() -> Unit)? = null

    val klok: Klok get() = opnemer.klok

    val geijkt: Boolean get() = ruisvloerDb != null

    /**
     * Begint te luisteren. [maak] krijgt op de hoofdthread de ruisvloer in dB zodra de ijking er is
     * en geeft terug wat er met het geluid moet gebeuren.
     */
    fun luister(bijFout: () -> Unit = {}, maak: (ruisvloerDb: Double) -> Verwerker) {
        stop()
        _fout.value = false
        val deze = beurt
        var verwerker: Verwerker? = null
        val doorgeefluik = Doorgeefluik()

        fun klaar(ruisvloer: Double) {
            if (deze != beurt || verwerker != null) return
            _ijking.value = null
            slaOver = null
            verwerker = maak(ruisvloer)
            // maak() kan zelf stoppen, bijvoorbeeld als er geen geluid mag klinken.
            if (deze == beurt) doorgeefluik.naar = verwerker
        }

        val bekend = ruisvloerDb
        if (bekend != null) {
            klaar(bekend)
            if (deze != beurt) return
        } else {
            val ijking = Sessieijking(SAMPLERATE)
            _ijking.value = IjkFase.STILTE
            slaOver = {
                // Een gemeten ruisvloer is ook zonder noot bruikbaar.
                ruisvloerDb = ijking.ruisvloerDb
                klaar(ijking.ruisvloerDb)
            }
            doorgeefluik.naar = { samples, aantal, _ ->
                val voor = ijking.fase
                val na = ijking.voegToe(samples, aantal)
                if (na != voor) scope.launch {
                    if (deze != beurt || verwerker != null) return@launch
                    if (na == IjkFase.KLAAR) {
                        ruisvloerDb = ijking.ruisvloerDb
                        klaar(ijking.ruisvloerDb)
                    } else {
                        _ijking.value = na
                    }
                }
            }
        }
        _luistert.value = true
        opnemer.start(
            bijFout = {
                if (deze == beurt) {
                    stop()
                    _fout.value = true
                    bijFout()
                }
            },
        ) { samples, aantal, begin -> doorgeefluik.naar?.invoke(samples, aantal, begin) }
    }

    /** Neemt op zonder ijking, voor de ijking van de vertraging en testopnames. */
    fun neemOp(bijFout: () -> Unit, verwerk: Verwerker) {
        stop()
        _fout.value = false
        val deze = beurt
        _luistert.value = true
        opnemer.start(
            bijFout = {
                if (deze == beurt) {
                    stop()
                    _fout.value = true
                    bijFout()
                }
            },
            ontvang = verwerk,
        )
    }

    fun slaIjkingOver() {
        slaOver?.invoke()
    }

    /** Opnieuw ijken bij de volgende keer luisteren, bijvoorbeeld in een andere kamer. */
    fun vergeetIjking() {
        ruisvloerDb = null
    }

    fun stop() {
        beurt++
        slaOver = null
        _ijking.value = null
        _luistert.value = false
        opnemer.stop()
    }

    private class Doorgeefluik {
        @Volatile
        var naar: Verwerker? = null
    }
}
