package nl.gitaarapp

import android.graphics.Color
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import nl.gitaarapp.ui.GitaarApp
import nl.gitaarapp.ui.thema.GitaarThema
import nl.gitaarapp.ui.thema.isDonker

class MainActivity : ComponentActivity() {
    private val onderdelen get() = (application as GitaarApplicatie).onderdelen

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            val voorkeuren by onderdelen.bewaarplaats.voorkeuren.collectAsStateWithLifecycle()
            // Tot de instellingen gelezen zijn staat er alleen de achtergrond; dat duurt een oogwenk.
            val nu = voorkeuren ?: return@setContent
            val donker = isDonker(nu.thema)
            LaunchedEffect(donker) {
                // Bovenaan ligt altijd palissander, dus daar altijd lichte tekens.
                enableEdgeToEdge(
                    statusBarStyle = SystemBarStyle.dark(Color.TRANSPARENT),
                    navigationBarStyle = if (donker) SystemBarStyle.dark(Color.TRANSPARENT) else SystemBarStyle.light(Color.TRANSPARENT, Color.TRANSPARENT),
                )
            }
            GitaarThema(donker) { GitaarApp(onderdelen, packageManager.getPackageInfo(packageName, 0).versionName.orEmpty()) }
        }
    }

    override fun onStop() {
        super.onStop()
        if (!isChangingConfigurations) onderdelen.naarAchtergrond()
    }
}
