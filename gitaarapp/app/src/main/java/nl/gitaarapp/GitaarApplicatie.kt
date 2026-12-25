package nl.gitaarapp

import android.Manifest
import android.app.Application
import android.content.Context
import android.content.pm.PackageManager
import android.os.SystemClock
import androidx.core.content.ContextCompat
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import nl.gitaarapp.audio.AudioEngine
import nl.gitaarapp.audio.Luisterpost
import nl.gitaarapp.audio.Microfoon
import nl.gitaarapp.audio.Oefenmotor
import nl.gitaarapp.audio.Opnemer
import nl.gitaarapp.audio.Speler
import nl.gitaarapp.audio.Uitgang
import nl.gitaarapp.audio.Uitgangen
import nl.gitaarapp.oefenen.Oefenregie
import nl.gitaarapp.oefenen.Sessiebeheer
import nl.gitaarapp.kern.inhoud.Week
import nl.gitaarapp.opslag.Bewaarplaats
import nl.gitaarapp.opslag.Logboekdatabase
import nl.gitaarapp.opslag.Testopnames
import java.io.File

/** Alles wat langer leeft dan een scherm. In tests zijn geluid en microfoon te vervangen. */
class Onderdelen(
    context: Context,
    val scope: CoroutineScope,
    val bewaarplaats: Bewaarplaats,
    val speler: Speler,
    opnemer: Opnemer,
    val uitgang: StateFlow<Uitgang>,
    val microfoonMag: () -> Boolean,
    monotoonMs: () -> Long = SystemClock::elapsedRealtime,
) {
    val luisterpost = Luisterpost(opnemer, scope)
    val motor = Oefenmotor(speler, luisterpost, scope, Dispatchers.Default)
    val regie = Oefenregie(motor, bewaarplaats, uitgang, microfoonMag, scope)
    val sessiebeheer = Sessiebeheer(motor, regie, bewaarplaats, scope, monotoonMs)
    val testopnames = Testopnames(File(context.filesDir, "testopnames"))

    init {
        // Alvast alle noten van de hals tot fret 12, zodat Start meteen begint.
        scope.launch(Dispatchers.Default) { motor.voorraad.bereidVoor((40..76).toList()) }
    }

    /** Zet een andere week klaar. Een sessie die nog open staat houdt zijn eigen week. */
    fun kiesWeek(week: Week) {
        scope.launch {
            bewaarplaats.wijzig { it.copy(week = week.nr) }
            regie.kiesWeek(week)
        }
    }

    /** De app gaat uit beeld: niets blijft op de achtergrond spelen of luisteren. */
    fun naarAchtergrond() {
        sessiebeheer.pauze()
        motor.stop()
        luisterpost.stop()
    }
}

open class GitaarApplicatie : Application() {
    val onderdelen: Onderdelen by lazy(LazyThreadSafetyMode.NONE) { maakOnderdelen() }

    protected open fun maakOnderdelen(): Onderdelen {
        val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
        return Onderdelen(
            context = this,
            scope = scope,
            bewaarplaats = Bewaarplaats.open(this, Logboekdatabase.open(this), scope),
            speler = AudioEngine(this),
            opnemer = Microfoon(this),
            uitgang = Uitgangen(this).huidig,
            microfoonMag = {
                ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED
            },
        )
    }
}
