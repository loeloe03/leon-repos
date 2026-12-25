package nl.gitaarapp.audio

import nl.gitaarapp.kern.maat.Bron
import nl.gitaarapp.kern.maat.Klok

/** Iets dat nu klinkt. Frame 0 van [klok] is het eerste sample van de bron. */
interface Weergave {
    val klok: Klok
    fun stop()
}

interface Speler {
    /**
     * Speelt [bron] vanaf het begin en stopt wat er nog klonk. Geeft null als Android nu geen
     * geluid toestaat, bijvoorbeeld tijdens een telefoongesprek.
     *
     * [bijEinde] komt op de hoofdthread als de bron klaar is of als Android de weergave afbreekt
     * (telefoon, koptelefoon los). Na [Weergave.stop] komt hij niet.
     */
    fun speel(bron: Bron, bijEinde: (onderbroken: Boolean) -> Unit = {}): Weergave?
}

/**
 * Verwerkt microfoongeluid op de opnamethread. [begin] is het framenummer van het eerste sample,
 * geteld vanaf het begin van de opname; daar rekent de [Opnemer.klok] ook in.
 */
typealias Verwerker = (samples: FloatArray, aantal: Int, begin: Long) -> Unit

/** Levert blokken geluid van de microfoon. */
interface Opnemer {
    /** Koppelt framenummers van de huidige opname aan de systeemklok. */
    val klok: Klok

    /**
     * Begint op te nemen en vervangt een eventuele vorige ontvanger. [ontvang] draait op de
     * opnamethread. [bijFout] komt op de hoofdthread. Vereist dat het microfoonrecht er al is.
     */
    fun start(bijFout: () -> Unit, ontvang: Verwerker)

    fun stop()
}
