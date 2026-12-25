package nl.gitaarapp.opslag

import android.content.Context
import androidx.room.ColumnInfo
import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.Room
import androidx.room.RoomDatabase
import kotlinx.coroutines.flow.Flow
import nl.gitaarapp.kern.regels.Gevoel
import nl.gitaarapp.kern.regels.Sessie

@Entity(tableName = "sessies")
data class SessieRij(
    @PrimaryKey(autoGenerate = true) val id: Long,
    @ColumnInfo(name = "tijd_ms", index = true) val tijdMs: Long,
    val week: Int,
    val patroon: Int,
    val bpm: Int,
    val minuten: Int,
    /** Naam uit [Gevoel]. */
    val gevoel: String,
    val notitie: String,
    @ColumnInfo(name = "percentage_goed") val percentageGoed: Double?,
    @ColumnInfo(name = "afwijking_ms") val afwijkingMs: Double?,
    @ColumnInfo(name = "spreiding_ms") val spreidingMs: Double?,
    @ColumnInfo(name = "zwakste_stap") val zwaksteStap: Int?,
    @ColumnInfo(name = "zwakste_akkoord") val zwaksteAkkoord: String?,
    /** Nu altijd akoestisch; een elektrische gitaar kan later. */
    val instrument: String,
) {
    fun sessie() = Sessie(
        id, tijdMs, week, patroon, bpm, minuten,
        Gevoel.entries.firstOrNull { it.name == gevoel } ?: Gevoel.GING_GOED,
        notitie, percentageGoed, afwijkingMs, spreidingMs, zwaksteStap, zwaksteAkkoord, instrument,
    )

    companion object {
        fun van(s: Sessie) = SessieRij(
            s.id, s.tijdMs, s.week, s.patroon, s.bpm, s.minuten, s.gevoel.name, s.notitie,
            s.percentageGoed, s.afwijkingMs, s.spreidingMs, s.zwaksteStap, s.zwaksteAkkoord, s.instrument,
        )
    }
}

@Dao
interface SessieDao {
    @Query("SELECT * FROM sessies ORDER BY tijd_ms DESC")
    fun alle(): Flow<List<SessieRij>>

    @Query("SELECT * FROM sessies ORDER BY tijd_ms DESC")
    suspend fun alleNu(): List<SessieRij>

    @Insert
    suspend fun voegToe(rij: SessieRij): Long

    @Insert
    suspend fun voegToe(rijen: List<SessieRij>)

    @Query("DELETE FROM sessies WHERE id = :id")
    suspend fun verwijder(id: Long)
}

/**
 * Elke wijziging van het schema krijgt een hogere versie én een migratie. Nooit
 * `fallbackToDestructiveMigration`: het logboek moet elke update overleven.
 */
@Database(entities = [SessieRij::class], version = 1, exportSchema = true)
abstract class Logboekdatabase : RoomDatabase() {
    abstract fun sessies(): SessieDao

    companion object {
        const val NAAM = "logboek.db"

        fun open(context: Context): Logboekdatabase =
            Room.databaseBuilder(context.applicationContext, Logboekdatabase::class.java, NAAM).build()
    }
}
