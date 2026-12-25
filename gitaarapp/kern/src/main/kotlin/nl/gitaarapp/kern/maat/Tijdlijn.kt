package nl.gitaarapp.kern.maat

import java.util.concurrent.atomic.AtomicReferenceArray

/** Eén geplande achtste noot. [maat] is negatief tijdens het aftellen. */
data class Achtste(
    val volgnummer: Long,
    val frame: Long,
    val lengte: Double,
    val maat: Int,
    val stap: Int,
    val bpm: Int,
) {
    val aftellen: Boolean get() = maat < 0
}

/**
 * Doorgeefluik van de audiothread (één schrijver) naar de UI en het luisteren (veel lezers).
 * De audiothread wacht nooit; lezers zien altijd hele gebeurtenissen.
 */
class Tijdlijn(private val capaciteit: Int = 512) {
    private val ring = AtomicReferenceArray<Achtste?>(capaciteit)

    @Volatile
    var aantal: Long = 0
        private set

    fun voegToe(achtste: Achtste) {
        ring.set((achtste.volgnummer % capaciteit).toInt(), achtste)
        aantal = achtste.volgnummer + 1
    }

    fun haal(volgnummer: Long): Achtste? {
        if (volgnummer < 0) return null
        return ring.get((volgnummer % capaciteit).toInt())?.takeIf { it.volgnummer == volgnummer }
    }

    /** De achtste die op [frame] klinkt, of null als die er niet (meer) is. */
    fun op(frame: Long): Achtste? {
        var nr = aantal - 1
        while (nr >= 0) {
            val achtste = haal(nr) ?: return null
            if (achtste.frame <= frame) return achtste
            nr--
        }
        return null
    }
}
