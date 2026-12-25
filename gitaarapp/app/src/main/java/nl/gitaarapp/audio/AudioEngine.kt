package nl.gitaarapp.audio

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioTimestamp
import android.media.AudioTrack
import android.os.Handler
import android.os.Looper
import android.os.Process
import androidx.core.content.ContextCompat
import nl.gitaarapp.kern.geluid.SAMPLERATE
import nl.gitaarapp.kern.maat.Bron
import nl.gitaarapp.kern.maat.Klok

/**
 * Speelt een [Bron] af op een eigen thread. De bron telt de samples; deze klasse schuift ze alleen
 * door en leest terug welk sample op welk moment uit de luidspreker komt.
 */
class AudioEngine(context: Context) : Speler {
    private val context = context.applicationContext
    private val audio = context.getSystemService(AudioManager::class.java)
    private val hoofd = Handler(Looper.getMainLooper())
    private var huidig: Spelend? = null

    private val eigenschappen = AudioAttributes.Builder()
        .setUsage(AudioAttributes.USAGE_MEDIA)
        .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC)
        .build()

    private val focus = AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN)
        .setAudioAttributes(eigenschappen)
        .setOnAudioFocusChangeListener({ wijziging ->
            // Een melding mag even over de maat heen; een gesprek of andere speler stopt hem.
            if (wijziging == AudioManager.AUDIOFOCUS_LOSS || wijziging == AudioManager.AUDIOFOCUS_LOSS_TRANSIENT) breekAf()
        }, hoofd)
        .build()

    private val koptelefoonLos = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) = breekAf()
    }
    private var luistertNaarLos = false

    override fun speel(bron: Bron, bijEinde: (Boolean) -> Unit): Weergave? {
        huidig?.stopZacht()
        if (audio.requestAudioFocus(focus) != AudioManager.AUDIOFOCUS_REQUEST_GRANTED) {
            ruimOp()
            return null
        }
        if (!luistertNaarLos) {
            // Alleen het systeem kan deze uitzending sturen, dus "exported" maakt niets open.
            ContextCompat.registerReceiver(
                context, koptelefoonLos, IntentFilter(AudioManager.ACTION_AUDIO_BECOMING_NOISY), ContextCompat.RECEIVER_EXPORTED,
            )
            luistertNaarLos = true
        }
        return Spelend(bron, bijEinde).also {
            huidig = it
            Thread(it::draai, "gitaar-audio").start()
        }
    }

    private fun breekAf() {
        val spelend = huidig ?: return
        spelend.stop()
        spelend.bijEinde(true)
    }

    private fun ruimOp() {
        huidig = null
        audio.abandonAudioFocusRequest(focus)
        if (luistertNaarLos) context.unregisterReceiver(koptelefoonLos)
        luistertNaarLos = false
    }

    private inner class Spelend(private val bron: Bron, val bijEinde: (Boolean) -> Unit) : Weergave {
        override val klok = Klok(SAMPLERATE)

        @Volatile
        private var gestopt = false

        private val stempel = AudioTimestamp()
        private var vorigeStempelNs = 0L
        private var geschreven = 0L
        private var haperingen = 0

        fun stopZacht() {
            gestopt = true
        }

        override fun stop() {
            if (gestopt) return
            gestopt = true
            if (huidig === this) ruimOp()
        }

        fun draai() {
            Process.setThreadPriority(Process.THREAD_PRIORITY_URGENT_AUDIO)
            val track = try {
                maakTrack()
            } catch (e: RuntimeException) {
                return meldEinde(onderbroken = true)
            }
            var gelukt = true
            try {
                val blok = FloatArray(BLOK)
                track.play()
                var meer = true
                while (meer && !gestopt && gelukt) {
                    meer = bron.render(blok, BLOK)
                    gelukt = schrijf(track, blok)
                    werkKlokBij(track)
                    vergrootBijHapering(track)
                }
                if (gestopt && gelukt) {
                    // Nog één blok dat naar stil loopt, zodat stoppen niet klikt.
                    bron.render(blok, BLOK)
                    for (i in blok.indices) blok[i] *= 1f - (i + 1f) / BLOK
                    schrijf(track, blok)
                }
                speelUit(track)
            } finally {
                track.release()
            }
            if (!gestopt) meldEinde(onderbroken = !gelukt)
        }

        private fun meldEinde(onderbroken: Boolean) {
            hoofd.post {
                if (gestopt) return@post
                stop()
                bijEinde(onderbroken)
            }
        }

        private fun schrijf(track: AudioTrack, blok: FloatArray): Boolean {
            val n = track.write(blok, 0, blok.size, AudioTrack.WRITE_BLOCKING)
            if (n > 0) geschreven += n
            return n == blok.size
        }

        private fun werkKlokBij(track: AudioTrack) {
            val nu = System.nanoTime()
            // In het begin vaak, zodat de cursor snel klopt; daarna een paar keer per seconde.
            val tussen = if (geschreven < 2 * SAMPLERATE) 20_000_000L else 200_000_000L
            if (nu - vorigeStempelNs < tussen) return
            vorigeStempelNs = nu
            if (track.getTimestamp(stempel) && stempel.framePosition > 0) {
                klok.werkBij(stempel.framePosition, stempel.nanoTime)
            } else if (!klok.bekend && geschreven > SAMPLERATE / 2) {
                // Toestel zonder tijdstempels: het punt waar de mixer leest, plus een gangbare uitlooptijd.
                val gelezen = track.playbackHeadPosition.toLong() and 0xffffffffL
                if (gelezen > 0) klok.werkBij(gelezen, nu + ZONDER_STEMPEL_NS)
            }
        }

        private fun vergrootBijHapering(track: AudioTrack) {
            val nu = track.underrunCount
            if (nu > haperingen) {
                haperingen = nu
                track.setBufferSizeInFrames(track.bufferSizeInFrames + 2 * BLOK)
            }
        }

        /** Wacht tot de buffer leeg is; release() zou het laatste stukje afkappen. */
        private fun speelUit(track: AudioTrack) {
            track.stop()
            val uiterlijk = System.nanoTime() + 500_000_000L
            while (System.nanoTime() < uiterlijk) {
                if ((track.playbackHeadPosition.toLong() and 0xffffffffL) >= geschreven) break
                Thread.sleep(5)
            }
            Thread.sleep(20)
        }

        private fun maakTrack(): AudioTrack {
            val formaat = AudioFormat.Builder()
                .setSampleRate(SAMPLERATE)
                .setEncoding(AudioFormat.ENCODING_PCM_FLOAT)
                .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
                .build()
            val minimaal = AudioTrack.getMinBufferSize(SAMPLERATE, AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_FLOAT)
                .coerceAtLeast(BLOK * 2 * Float.SIZE_BYTES)
            val track = AudioTrack.Builder()
                .setAudioAttributes(eigenschappen)
                .setAudioFormat(formaat)
                .setTransferMode(AudioTrack.MODE_STREAM)
                .setPerformanceMode(AudioTrack.PERFORMANCE_MODE_LOW_LATENCY)
                .setBufferSizeInBytes(minimaal * 4)
                .build()
            check(track.state == AudioTrack.STATE_INITIALIZED)
            // Klein beginnen voor snelle reactie; bij een hapering groeit hij tot de volle maat.
            track.setBufferSizeInFrames(minimaal / Float.SIZE_BYTES + BLOK)
            return track
        }
    }

    private companion object {
        const val BLOK = 192
        const val ZONDER_STEMPEL_NS = 30_000_000L
    }
}
