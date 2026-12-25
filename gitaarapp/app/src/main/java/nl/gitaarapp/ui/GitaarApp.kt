package nl.gitaarapp.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import nl.gitaarapp.Onderdelen
import nl.gitaarapp.audio.Motorstand
import nl.gitaarapp.oefenen.Dagstand
import nl.gitaarapp.kern.inhoud.Akkoord
import nl.gitaarapp.kern.inhoud.Akkoorden
import nl.gitaarapp.kern.regels.Bloksoort
import nl.gitaarapp.ui.onderdelen.Hoofdknop
import nl.gitaarapp.ui.onderdelen.Houtkop
import nl.gitaarapp.ui.onderdelen.Iconen
import nl.gitaarapp.ui.onderdelen.Nevenknop
import nl.gitaarapp.ui.onderdelen.Zijmarge
import nl.gitaarapp.ui.schermen.AkkoordcheckModel
import nl.gitaarapp.ui.schermen.AkkoordcheckScherm
import nl.gitaarapp.ui.schermen.IjkModel
import nl.gitaarapp.ui.schermen.IjkScherm
import nl.gitaarapp.ui.schermen.InstellingenModel
import nl.gitaarapp.ui.schermen.InstellingenScherm
import nl.gitaarapp.ui.schermen.PatronenModel
import nl.gitaarapp.ui.schermen.PatronenScherm
import nl.gitaarapp.ui.schermen.StemModel
import nl.gitaarapp.ui.schermen.StemScherm
import nl.gitaarapp.ui.schermen.TestopnameModel
import nl.gitaarapp.ui.schermen.TestopnameScherm
import nl.gitaarapp.ui.schermen.WisselsModel
import nl.gitaarapp.ui.schermen.WisselsScherm

enum class Tab(val route: String, val titel: String, val icoon: ImageVector) {
    VANDAAG("vandaag", "Vandaag", Iconen.Vandaag),
    PATRONEN("patronen", "Patronen", Iconen.Patronen),
    HALS("hals", "Hals", Iconen.Hals),
    SCHEMA("schema", "Schema", Iconen.Schema),
    LOGBOEK("logboek", "Logboek", Iconen.Logboek),
}

private object Route {
    const val STEMMEN = "stemmen"
    const val AKKOORDCHECK = "akkoordcheck"
    const val WISSELS = "wissels/{a}/{b}"
    const val INSTELLINGEN = "instellingen"
    const val IJKEN = "ijken"
    const val TESTOPNAMES = "testopnames"
    const val MUZIEK = "muziek"

    fun wissels(a: Akkoord, b: Akkoord) = "wissels/${a.naam}/${b.naam}"
}

@Composable
fun GitaarApp(onderdelen: Onderdelen, versie: String) {
    val nav = rememberNavController()
    val plek by nav.currentBackStackEntryAsState()
    val motor by onderdelen.motor.stand.collectAsStateWithLifecycle()
    val dag by onderdelen.sessiebeheer.stand.collectAsStateWithLifecycle()

    // Tijdens oefenen heb je je handen vol: het scherm blijft aan.
    val view = LocalView.current
    val oefent = motor.bezig || dag.sessie.loopt
    DisposableEffect(view, oefent) {
        view.keepScreenOn = oefent
        onDispose { view.keepScreenOn = false }
    }

    Kader(
        tab = Tab.entries.firstOrNull { it.route == plek?.destination?.route }, motor, dag,
        bijTab = nav::naarTab,
        bijTempo = { onderdelen.motor.zetTempo(motor.bpm + it) },
        bijStartStop = {
            when {
                motor.bezig -> onderdelen.motor.stop()
                plek?.destination?.route == Tab.PATRONEN.route -> onderdelen.regie.startPatroon()
                plek?.destination?.route == Route.WISSELS -> onderdelen.regie.startWissels(plek!!.akkoord("a"), plek!!.akkoord("b"))
                else -> onderdelen.regie.startMetronoom()
            }
        },
        bijPauze = { onderdelen.sessiebeheer.run { if (dag.sessie.loopt) pauze() else verder() } },
        bijKlaar = onderdelen.sessiebeheer::klaar,
        bijVolgende = { nav.begin(it, onderdelen) },
        bijAfsluiten = {
            onderdelen.sessiebeheer.wisAfgelopen()
            nav.naarTab(Tab.VANDAAG)
        },
    ) { Schermen(nav, onderdelen, versie) }
}

/** Het vaste kader: inhoud, tempobalk en navigatie. */
@Composable
fun Kader(
    tab: Tab?,
    motor: Motorstand,
    dag: Dagstand,
    bijTab: (Tab) -> Unit = {},
    bijTempo: (Int) -> Unit = {},
    bijStartStop: () -> Unit = {},
    bijPauze: () -> Unit = {},
    bijKlaar: () -> Unit = {},
    bijVolgende: (Bloksoort) -> Unit = {},
    bijAfsluiten: () -> Unit = {},
    inhoud: @Composable () -> Unit,
) {
    Surface(color = MaterialTheme.colorScheme.background) {
        Column(Modifier.fillMaxSize()) {
            Box(Modifier.weight(1f)) { inhoud() }
            Tempobalk(motor, dag, bijTempo, bijStartStop, bijPauze, bijKlaar, bijVolgende, bijAfsluiten)
            NavigationBar(containerColor = MaterialTheme.colorScheme.surfaceContainerHigh) {
                for (t in Tab.entries) NavigationBarItem(
                    selected = t == tab,
                    onClick = { bijTab(t) },
                    icon = { Icon(t.icoon, null) },
                    label = { Text(t.titel, maxLines = 1, style = MaterialTheme.typography.labelSmall) },
                )
            }
        }
    }
}

private fun androidx.navigation.NavBackStackEntry.akkoord(naam: String): Akkoord = Akkoorden.van(arguments!!.getString(naam)!!)

fun NavHostController.naarTab(tab: Tab) = navigate(tab.route) {
    popUpTo(graph.startDestinationId) { saveState = true }
    launchSingleTop = true
    restoreState = true
}

/** Start een oefenblok en opent het scherm dat erbij hoort. */
fun NavHostController.begin(blok: Bloksoort, onderdelen: Onderdelen) {
    onderdelen.sessiebeheer.begin(blok)
    val week = onderdelen.sessiebeheer.stand.value.week
    when (blok) {
        Bloksoort.WISSELS -> navigate(Route.wissels(week.wissel.first, week.wissel.second)) { launchSingleTop = true }
        Bloksoort.PATROON -> naarTab(Tab.PATRONEN)
        Bloksoort.DRIEKLANKEN -> naarTab(Tab.HALS)
        Bloksoort.MUZIEK -> navigate(Route.MUZIEK) { launchSingleTop = true }
    }
}

@Composable
private fun Schermen(nav: NavHostController, onderdelen: Onderdelen, versie: String) {
    val terug: () -> Unit = { nav.popBackStack() }
    val menu: @Composable () -> Unit = { Hoofdmenu(nav) }
    NavHost(nav, startDestination = Tab.VANDAAG.route) {
        composable(Tab.VANDAAG.route) {
            Nogniet("Vandaag", menu) {
                Hoofdknop("Patronen") { nav.naarTab(Tab.PATRONEN) }
                for ((naam, route) in listOf("Stemmen" to Route.STEMMEN, "Akkoordcheck" to Route.AKKOORDCHECK, "Vertraging ijken" to Route.IJKEN)) {
                    Nevenknop(naam) { nav.navigate(route) }
                }
            }
        }
        composable(Tab.PATRONEN.route) {
            PatronenScherm(viewModel { PatronenModel(onderdelen) }, { menu() }, naarIjken = { nav.navigate(Route.IJKEN) })
        }
        composable(Tab.HALS.route) { Nogniet("Hals", menu) }
        composable(Tab.SCHEMA.route) { Nogniet("Schema", menu) }
        composable(Tab.LOGBOEK.route) { Nogniet("Logboek", menu) }
        composable(Route.STEMMEN) { StemScherm(viewModel { StemModel(onderdelen) }, terug) }
        composable(Route.AKKOORDCHECK) {
            AkkoordcheckScherm(viewModel { AkkoordcheckModel(onderdelen) }, terug, naarWissels = { a ->
                val week = onderdelen.regie.week.wissel
                val b = listOf(week.first, week.second, Akkoorden.alle.first(), Akkoorden.alle[1]).first { it != a }
                nav.navigate(Route.wissels(a, b))
            })
        }
        composable(Route.WISSELS) { plek -> WisselsScherm(viewModel { WisselsModel(onderdelen, plek.akkoord("a"), plek.akkoord("b")) }, terug) }
        composable(Route.INSTELLINGEN) {
            InstellingenScherm(
                viewModel { InstellingenModel(onderdelen) }, versie, terug,
                naarIjken = { nav.navigate(Route.IJKEN) }, naarTestopnames = { nav.navigate(Route.TESTOPNAMES) },
            )
        }
        composable(Route.IJKEN) { IjkScherm(viewModel { IjkModel(onderdelen) }, terug) }
        composable(Route.TESTOPNAMES) { TestopnameScherm(viewModel { TestopnameModel(onderdelen) }, terug) }
    }
}

@Composable
private fun Nogniet(titel: String, menu: @Composable () -> Unit, knoppen: @Composable () -> Unit = {}) {
    Column {
        Houtkop(titel, actie = { menu() })
        Column(Modifier.padding(Zijmarge), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Text("Dit scherm komt in de volgende versie. Patronen, stemmen en de akkoordcheck werken al.", style = MaterialTheme.typography.bodyLarge)
            knoppen()
        }
    }
}

@Composable
private fun Hoofdmenu(nav: NavHostController) {
    var open by remember { mutableStateOf(false) }
    Box {
        IconButton({ open = true }) { Icon(Iconen.Meer, "Menu", tint = nl.gitaarapp.ui.thema.Hout.Vuren) }
        DropdownMenu(open, { open = false }) {
            for ((naam, route) in listOf("Stemmen" to Route.STEMMEN, "Akkoordcheck" to Route.AKKOORDCHECK, "Instellingen" to Route.INSTELLINGEN)) {
                DropdownMenuItem({ Text(naam, style = MaterialTheme.typography.bodyLarge) }, onClick = {
                    open = false
                    nav.navigate(route) { launchSingleTop = true }
                })
            }
        }
    }
}
