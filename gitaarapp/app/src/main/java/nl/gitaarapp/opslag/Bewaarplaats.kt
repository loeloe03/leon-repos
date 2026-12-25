package nl.gitaarapp.opslag

import android.content.Context
import androidx.datastore.core.CorruptionException
import androidx.datastore.core.DataStore
import androidx.datastore.core.DataStoreFactory
import androidx.datastore.core.Serializer
import androidx.datastore.core.handlers.ReplaceFileCorruptionHandler
import androidx.datastore.dataStoreFile
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.plus
import nl.gitaarapp.kern.regels.Logboek
import nl.gitaarapp.kern.regels.Logboekbestand
import nl.gitaarapp.kern.regels.Sessie
import nl.gitaarapp.kern.regels.Temporegels
import nl.gitaarapp.kern.regels.Voorkeuren
import java.io.InputStream
import java.io.OutputStream

private object VoorkeurenSerializer : Serializer<Voorkeuren> {
    override val defaultValue = Voorkeuren()

    override suspend fun readFrom(input: InputStream): Voorkeuren = try {
        Voorkeuren.lees(input.readBytes().decodeToString())
    } catch (e: IllegalArgumentException) {
        throw CorruptionException("Voorkeuren onleesbaar", e)
    }

    override suspend fun writeTo(t: Voorkeuren, output: OutputStream) = output.write(Voorkeuren.schrijf(t).encodeToByteArray())
}

/** Instellingen en voortgang in DataStore, sessies in Room. */
class Bewaarplaats(private val voorkeurenOpslag: DataStore<Voorkeuren>, private val sessieDao: SessieDao, scope: CoroutineScope) {
    /** Null tot het bestand gelezen is, zodat schermen niet eerst met standaardwaarden verschijnen. */
    val voorkeuren: StateFlow<Voorkeuren?> = voorkeurenOpslag.data.stateIn(scope, SharingStarted.Eagerly, null)

    val sessies: StateFlow<List<Sessie>?> = sessieDao.alle()
        .map { rijen -> rijen.map(SessieRij::sessie) }
        .stateIn(scope, SharingStarted.Eagerly, null)

    /** De laatst bekende waarde, of de standaard als er nog niets gelezen is. */
    val nu: Voorkeuren get() = voorkeuren.value ?: Voorkeuren()

    suspend fun wijzig(verandering: (Voorkeuren) -> Voorkeuren): Voorkeuren = voorkeurenOpslag.updateData { verandering(it) }

    suspend fun bewaar(sessie: Sessie): Long = sessieDao.voegToe(SessieRij.van(sessie))

    suspend fun verwijder(sessie: Sessie) = sessieDao.verwijder(sessie.id)

    suspend fun exporteer(): String {
        val v = voorkeurenOpslag.updateData { it }
        return Logboek.schrijf(Logboekbestand(sessies = sessieDao.alleNu().map(SessieRij::sessie), week = v.week, tempos = v.tempos))
    }

    /**
     * Voegt sessies toe die er nog niet zijn en geeft het aantal terug. Week en tempo's komen alleen
     * mee als het logboek hier nog leeg was, bijvoorbeeld na opnieuw installeren.
     */
    suspend fun importeer(tekst: String): Int {
        val bestand = Logboek.lees(tekst)
        val bestaand = sessieDao.alleNu().map(SessieRij::sessie)
        val nieuw = Logboek.nieuw(bestaand, bestand.sessies)
        sessieDao.voegToe(nieuw.map(SessieRij::van))
        if (bestaand.isEmpty()) {
            wijzig { v ->
                v.copy(
                    week = bestand.week?.takeIf { it in 1..12 } ?: v.week,
                    tempos = v.tempos + bestand.tempos.filterKeys { it in 1..12 }.mapValues { Temporegels.begrens(it.value) },
                )
            }
        }
        return nieuw.size
    }

    companion object {
        fun open(context: Context, database: Logboekdatabase, scope: CoroutineScope): Bewaarplaats {
            val opslag = DataStoreFactory.create(
                serializer = VoorkeurenSerializer,
                corruptionHandler = ReplaceFileCorruptionHandler { Voorkeuren() },
                scope = scope + Dispatchers.IO,
            ) { context.applicationContext.dataStoreFile("voorkeuren.json") }
            return Bewaarplaats(opslag, database.sessies(), scope)
        }
    }
}
