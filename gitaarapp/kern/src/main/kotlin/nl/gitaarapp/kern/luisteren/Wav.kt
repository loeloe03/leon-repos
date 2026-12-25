package nl.gitaarapp.kern.luisteren

import java.nio.ByteBuffer
import java.nio.ByteOrder

/** Leest en schrijft WAV-bestanden in 16 bit PCM. Meerdere kanalen worden bij het lezen gemengd. */
object Wav {
    class Opname(val samples: FloatArray, val samplerate: Int)

    private const val KOP = 44

    fun schrijf(samples: FloatArray, samplerate: Int, aantal: Int = samples.size): ByteArray {
        val b = ByteBuffer.allocate(KOP + aantal * 2).order(ByteOrder.LITTLE_ENDIAN)
        b.put("RIFF".toByteArray()).putInt(KOP - 8 + aantal * 2).put("WAVE".toByteArray())
        b.put("fmt ".toByteArray()).putInt(16).putShort(1).putShort(1)
        b.putInt(samplerate).putInt(samplerate * 2).putShort(2).putShort(16)
        b.put("data".toByteArray()).putInt(aantal * 2)
        for (i in 0 until aantal) b.putShort((samples[i].coerceIn(-1f, 1f) * 32_767).toInt().toShort())
        return b.array()
    }

    fun lees(bytes: ByteArray): Opname {
        val b = ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN)
        fun naam() = ByteArray(4).also { b.get(it) }.toString(Charsets.US_ASCII)
        require(bytes.size >= KOP && naam() == "RIFF") { "Geen WAV-bestand" }
        b.int
        require(naam() == "WAVE") { "Geen WAV-bestand" }
        var kanalen = 1
        var samplerate = 0
        while (b.remaining() >= 8) {
            val deel = naam()
            val lengte = b.int
            when (deel) {
                "fmt " -> {
                    val begin = b.position()
                    val soort = b.short.toInt()
                    kanalen = b.short.toInt()
                    samplerate = b.int
                    b.position(begin + 14)
                    val bits = b.short.toInt()
                    require(soort == 1 && bits == 16) { "Alleen 16 bit PCM wordt gelezen" }
                    b.position(begin + lengte)
                }
                "data" -> {
                    val n = minOf(lengte, b.remaining()) / 2 / kanalen
                    return Opname(
                        FloatArray(n) {
                            var som = 0
                            repeat(kanalen) { som += b.short }
                            som / (32_768f * kanalen)
                        },
                        samplerate,
                    )
                }
                else -> b.position(b.position() + minOf(b.remaining(), lengte + lengte % 2))
            }
        }
        error("WAV-bestand zonder geluid")
    }
}
