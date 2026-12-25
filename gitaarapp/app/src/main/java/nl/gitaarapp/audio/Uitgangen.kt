package nl.gitaarapp.audio

import android.content.Context
import android.media.AudioDeviceCallback
import android.media.AudioDeviceInfo
import android.media.AudioManager
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

/** Waar het geluid uit komt. [sleutel] bewaart de geijkte vertraging per uitgang. */
data class Uitgang(val sleutel: String, val naam: String, val koptelefoon: Boolean, val bluetooth: Boolean = false) {
    companion object {
        val LUIDSPREKER = Uitgang("luidspreker", "Luidspreker", koptelefoon = false)
    }
}

class Uitgangen(context: Context) {
    private val audio = context.getSystemService(AudioManager::class.java)
    private val _huidig = MutableStateFlow(bepaal())
    val huidig: StateFlow<Uitgang> = _huidig.asStateFlow()

    init {
        audio.registerAudioDeviceCallback(
            object : AudioDeviceCallback() {
                override fun onAudioDevicesAdded(toegevoegd: Array<AudioDeviceInfo>) = werkBij()
                override fun onAudioDevicesRemoved(weg: Array<AudioDeviceInfo>) = werkBij()
            },
            null,
        )
    }

    private fun werkBij() {
        _huidig.value = bepaal()
    }

    private fun bepaal(): Uitgang {
        val apparaten = audio.getDevices(AudioManager.GET_DEVICES_OUTPUTS)
        fun zoek(vararg soorten: Int) = apparaten.firstOrNull { it.type in soorten }
        // Zelfde volgorde als Android: bedraad gaat voor bluetooth, bluetooth voor de luidspreker.
        zoek(AudioDeviceInfo.TYPE_WIRED_HEADPHONES, AudioDeviceInfo.TYPE_WIRED_HEADSET)
            ?.let { return Uitgang("bedraad", "Bedrade koptelefoon", koptelefoon = true) }
        zoek(AudioDeviceInfo.TYPE_USB_HEADSET, AudioDeviceInfo.TYPE_USB_DEVICE)
            ?.let { return Uitgang("usb", "USB-C-koptelefoon", koptelefoon = true) }
        zoek(AudioDeviceInfo.TYPE_BLUETOOTH_A2DP, TYPE_BLE_HEADSET)
            ?.let { return Uitgang("bluetooth ${it.productName}", "Bluetooth (${it.productName})", koptelefoon = true, bluetooth = true) }
        return Uitgang.LUIDSPREKER
    }

    private companion object {
        /** AudioDeviceInfo.TYPE_BLE_HEADSET, bestaat vanaf Android 12. */
        const val TYPE_BLE_HEADSET = 26
    }
}
