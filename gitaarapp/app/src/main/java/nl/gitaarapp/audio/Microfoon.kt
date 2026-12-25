package nl.gitaarapp.audio

import android.annotation.SuppressLint
import android.content.Context
import android.media.AudioDeviceInfo
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioRecord
import android.media.AudioTimestamp
import android.media.MediaRecorder
import android.media.audiofx.AcousticEchoCanceler
import android.media.audiofx.AudioEffect
import android.media.audiofx.AutomaticGainControl
import android.media.audiofx.NoiseSuppressor
import android.os.Handler
import android.os.Looper
import android.os.Process
import nl.gitaarapp.kern.geluid.SAMPLERATE
import nl.gitaarapp.kern.maat.Klok

/**
 * Neemt op in mono op 48 kHz met zo min mogelijk bewerking. Het geluid gaat alleen naar de
 * ontvanger en wordt hier nergens bewaard.
 */
class Microfoon(context: Context) : Opnemer {
    private val audio = context.getSystemService(AudioManager::class.java)
    private val hoofd = Handler(Looper.getMainLooper())

    @Volatile
    private var huidig: Draad? = null

    /** Ook na [stop]: de volgende opname wacht tot deze echt klaar is. */
    private var laatste: Thread? = null

    override val klok: Klok get() = huidig?.klok ?: ONBEKEND

    override fun start(bijFout: () -> Unit, ontvang: Verwerker) {
        stop()
        huidig = Draad(laatste, bijFout, ontvang).also {
            laatste = it
            it.start()
        }
    }

    override fun stop() {
        huidig?.gestopt = true
        huidig = null
    }

    private inner class Draad(
        private var vorige: Thread?,
        private val bijFout: () -> Unit,
        private val ontvang: Verwerker,
    ) : Thread("gitaar-microfoon") {
        val klok = Klok(SAMPLERATE)

        @Volatile
        var gestopt = false

        override fun run() {
            Process.setThreadPriority(Process.THREAD_PRIORITY_URGENT_AUDIO)
            // Twee opnames tegelijk geeft op sommige toestellen stilte.
            vorige?.join(1_000)
            vorige = null
            if (gestopt) return
            val record = try {
                maakRecord()
            } catch (e: RuntimeException) {
                return meldFout()
            }
            val effecten = zonderBewerking(record.audioSessionId)
            var gelukt = true
            try {
                record.startRecording()
                val blok = FloatArray(BLOK)
                val stempel = AudioTimestamp()
                var gelezen = 0L
                while (!gestopt) {
                    val n = record.read(blok, 0, BLOK, AudioRecord.READ_BLOCKING)
                    if (n <= 0) {
                        gelukt = false
                        break
                    }
                    val nu = System.nanoTime()
                    gelezen += n
                    val gestempeld = record.getTimestamp(stempel, AudioTimestamp.TIMEBASE_MONOTONIC) == AudioRecord.SUCCESS
                    if (gestempeld && stempel.framePosition > 0) klok.werkBij(stempel.framePosition, stempel.nanoTime)
                    else if (!gestempeld) klok.werkBij(gelezen, nu)
                    if (!gestopt) ontvang(blok, n, gelezen - n)
                }
                record.stop()
            } catch (e: IllegalStateException) {
                gelukt = false
            } finally {
                effecten.forEach { it.release() }
                record.release()
            }
            if (!gelukt) meldFout()
        }

        private fun meldFout() {
            hoofd.post {
                if (!gestopt) {
                    this@Microfoon.stop()
                    bijFout()
                }
            }
        }
    }

    // Het recht wordt gevraagd voordat een scherm hier komt; zonder recht faalt het bouwen en komt bijFout.
    @SuppressLint("MissingPermission")
    private fun maakRecord(): AudioRecord {
        val onbewerkt = audio.getProperty(AudioManager.PROPERTY_SUPPORT_AUDIO_SOURCE_UNPROCESSED) == "true"
        val minimaal = AudioRecord.getMinBufferSize(SAMPLERATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_FLOAT)
        val record = AudioRecord.Builder()
            .setAudioSource(if (onbewerkt) MediaRecorder.AudioSource.UNPROCESSED else MediaRecorder.AudioSource.VOICE_RECOGNITION)
            .setAudioFormat(
                AudioFormat.Builder()
                    .setSampleRate(SAMPLERATE)
                    .setEncoding(AudioFormat.ENCODING_PCM_FLOAT)
                    .setChannelMask(AudioFormat.CHANNEL_IN_MONO)
                    .build(),
            )
            // Ruim, zodat een druk moment op de telefoon geen gat in de opname geeft.
            .setBufferSizeInBytes(maxOf(minimaal * 2, SAMPLERATE / 2 * Float.SIZE_BYTES))
            .build()
        check(record.state == AudioRecord.STATE_INITIALIZED)
        // De microfoon in het snoer van een headset hangt niet bij de gitaar.
        audio.getDevices(AudioManager.GET_DEVICES_INPUTS)
            .firstOrNull { it.type == AudioDeviceInfo.TYPE_BUILTIN_MIC }
            ?.let(record::setPreferredDevice)
        return record
    }

    private fun zonderBewerking(sessie: Int): List<AudioEffect> = listOfNotNull(
        if (AutomaticGainControl.isAvailable()) AutomaticGainControl.create(sessie) else null,
        if (NoiseSuppressor.isAvailable()) NoiseSuppressor.create(sessie) else null,
        if (AcousticEchoCanceler.isAvailable()) AcousticEchoCanceler.create(sessie) else null,
    ).onEach { it.enabled = false }

    private companion object {
        const val BLOK = 480
        val ONBEKEND = Klok(SAMPLERATE)
    }
}
