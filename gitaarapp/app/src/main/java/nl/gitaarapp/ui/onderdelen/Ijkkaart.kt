package nl.gitaarapp.ui.onderdelen

import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import nl.gitaarapp.kern.luisteren.IjkFase

/** De korte ijking aan het begin: zeg wat er nu moet gebeuren, groot en in één zin. */
@Composable
fun Ijkkaart(fase: IjkFase, modifier: Modifier = Modifier, bijOverslaan: () -> Unit) {
    val (kop, uitleg) = when (fase) {
        IjkFase.STILTE -> "Even stil" to "Twee seconden, zodat de app hoort hoe stil je kamer is."
        IjkFase.NOOT, IjkFase.KLAAR -> "Speel één losse noot" to "Zo hard als je normaal speelt."
        IjkFase.TE_ZACHT -> "Ik hoor je gitaar nog niet goed" to "Speel een noot wat harder, of leg de telefoon dichter bij het klankgat."
    }
    Kaart(modifier.semantics { liveRegion = LiveRegionMode.Polite }, nadruk = true) {
        Text(kop, style = MaterialTheme.typography.headlineMedium)
        Text(uitleg, style = MaterialTheme.typography.bodyLarge)
        if (fase == IjkFase.STILTE) LinearProgressIndicator(Modifier.fillMaxWidth())
        Nevenknop(if (fase == IjkFase.TE_ZACHT) "Toch doorgaan" else "Overslaan", bijTik = bijOverslaan)
    }
}
