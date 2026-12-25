package nl.gitaarapp.ui.schermen

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import nl.gitaarapp.Onderdelen
import nl.gitaarapp.kern.geluid.SAMPLERATE
import nl.gitaarapp.kern.hals.Drieklank
import nl.gitaarapp.kern.hals.Drieklankvorm
import nl.gitaarapp.kern.hals.Drieklankvormen
import nl.gitaarapp.kern.hals.Quizbak
import nl.gitaarapp.kern.hals.Quizvraag
import nl.gitaarapp.kern.hals.Snarengroep
import nl.gitaarapp.kern.inhoud.Akkoorden
import nl.gitaarapp.kern.inhoud.Noot
import nl.gitaarapp.kern.luisteren.Drieklankquiz
import nl.gitaarapp.kern.luisteren.Drieklankuitslag
import nl.gitaarapp.kern.luisteren.IjkFase
import nl.gitaarapp.kern.luisteren.Klankoordeel
import nl.gitaarapp.kern.luisteren.Klinkt
import nl.gitaarapp.kern.regels.Bloksoort
import nl.gitaarapp.ui.onderdelen.Halsbeeld
import nl.gitaarapp.ui.onderdelen.Hoofdknop
import nl.gitaarapp.ui.onderdelen.Houtkop
import nl.gitaarapp.ui.onderdelen.Iconen
import nl.gitaarapp.ui.onderdelen.Ijkkaart
import nl.gitaarapp.ui.onderdelen.Keuzerij
import nl.gitaarapp.ui.onderdelen.Kiezer
import nl.gitaarapp.ui.onderdelen.Microfoonvraag
import nl.gitaarapp.ui.onderdelen.Nevenknop
import nl.gitaarapp.ui.onderdelen.Zijmarge
import nl.gitaarapp.ui.onderdelen.rememberMicrofoonrecht

enum class Halsmodus(val naam: String) { LEREN("Leren"), SPEELQUIZ("Speelquiz"), KIJKQUIZ("Kijkquiz") }

data class Quizscore(val goed: Int = 0, val gedaan: Int = 0) {
    fun met(raak: Boolean) = Quizscore(goed + if (raak) 1 else 0, gedaan + 1)
}

/** [uitslag] is van de laatste poging. [mis] zodra er bij deze vraag een poging fout ging. */
data class Speelvraag(val drieklank: Drieklank, val uitslag: Drieklankuitslag? = null, val mis: Boolean = false)

data class Kijkvraag(val vraag: Quizvraag, val antwoord: String? = null) {
    val goed: Boolean get() = antwoord == vraag.goedeAntwoord
}

data class Halsstand(
    val drieklank: Drieklank = Drieklank.van("Am"),
    val groep: Snarengroep = Snarengroep.HOOG,
    val modus: Halsmodus = Halsmodus.LEREN,
    val gekozen: Drieklankvorm? = null,
    val speelvraag: Speelvraag? = null,
    val kijkvraag: Kijkvraag? = null,
    val score: Quizscore = Quizscore(),
) {
    val vormen: List<Drieklankvorm> get() = Drieklankvormen.van(drieklank, groep)
}

class HalsModel(private val onderdelen: Onderdelen) : ViewModel() {
    private val _stand = MutableStateFlow(
        onderdelen.sessiebeheer.stand.value.let { if (it.begonnenOpMs != null) it.week else onderdelen.regie.week }
            .let { Halsstand(Drieklank.van(it.drieklank), it.drieklankSnaren) },
    )
    val stand: StateFlow<Halsstand> = _stand.asStateFlow()
    val dag = onderdelen.sessiebeheer.stand
    val motor = onderdelen.motor.stand
    val ijking = onderdelen.luisterpost.ijking
    val fout = onderdelen.luisterpost.fout
    val magLuisteren = onderdelen.microfoonMag

    private var bak = nieuweBak(_stand.value.groep)

    /** De quiz gaat over de akkoorden die de app gebruikt. */
    private fun nieuweBak(groep: Snarengroep) = Quizbak(
        Akkoorden.alle.flatMap { Drieklankvormen.van(Drieklank.van(it.naam), groep) },
        onderdelen.bewaarplaats.nu.quizfouten,
    )

    fun kiesDrieklank(drieklank: Drieklank) = _stand.update { it.copy(drieklank = drieklank, gekozen = null) }

    fun kiesGroep(groep: Snarengroep) {
        if (groep == _stand.value.groep) return
        stopSpeelquiz()
        bak = nieuweBak(groep)
        _stand.update { it.copy(groep = groep, gekozen = null, kijkvraag = null) }
        if (_stand.value.modus == Halsmodus.KIJKQUIZ) volgendeKijkvraag()
    }

    fun kiesModus(modus: Halsmodus) {
        if (modus == _stand.value.modus) return
        stopSpeelquiz()
        _stand.update { it.copy(modus = modus, score = Quizscore(), kijkvraag = null, gekozen = null) }
        if (modus == Halsmodus.KIJKQUIZ) volgendeKijkvraag()
    }

    fun laatHoren(vorm: Drieklankvorm) {
        _stand.update { it.copy(gekozen = vorm) }
        onderdelen.motor.laatHoren(vorm.noten)
    }

    private fun verwerk(drieklank: Drieklank, goed: Boolean) {
        bak.verwerk(drieklank, goed)
        val fouten = bak.stand
        onderdelen.scope.launch { onderdelen.bewaarplaats.wijzig { it.copy(quizfouten = fouten) } }
        _stand.update { it.copy(score = it.score.met(goed)) }
    }

    // Kijkquiz

    fun volgendeKijkvraag() = _stand.update { it.copy(kijkvraag = Kijkvraag(bak.volgende())) }

    fun antwoord(naam: String) {
        val nu = _stand.value.kijkvraag ?: return
        if (nu.antwoord != null) return
        val beantwoord = nu.copy(antwoord = naam)
        _stand.update { it.copy(kijkvraag = beantwoord) }
        verwerk(nu.vraag.vorm.drieklank, beantwoord.goed)
        onderdelen.motor.laatHoren(nu.vraag.vorm.noten)
    }

    // Speelquiz: na elke poging even wachten tot de snaren stil zijn, dan vanzelf weer luisteren.

    private class Beurt(val quiz: Drieklankquiz, var wacht: Int, val bijBegin: () -> Unit)

    @Volatile
    private var beurt: Beurt? = null
    private var ruisvloer = 0.0

    fun beginSpeelquiz() {
        onderdelen.motor.stop()
        _stand.update { it.copy(speelvraag = Speelvraag(bak.volgende().vorm.drieklank), score = Quizscore()) }
        onderdelen.luisterpost.luister(bijFout = ::stopSpeelquiz) { ruis ->
            ruisvloer = ruis
            luisterNaarVraag(wachtMs = 0);
            { samples, aantal, _ ->
                val nu = beurt
                if (nu != null) {
                    if (nu.wacht > 0) {
                        nu.wacht -= aantal
                        if (nu.wacht <= 0) onderdelen.scope.launch { if (beurt === nu) nu.bijBegin() }
                    } else {
                        nu.quiz.voegToe(samples, aantal)?.let { uit ->
                            onderdelen.scope.launch { if (beurt === nu) bijPoging(uit) }
                        }
                    }
                }
            }
        }
    }

    private fun luisterNaarVraag(wachtMs: Int, bijBegin: () -> Unit = {}, drieklank: Drieklank = _stand.value.speelvraag!!.drieklank) {
        val vormen = Drieklankvormen.van(drieklank, _stand.value.groep)
        beurt = Beurt(Drieklankquiz(vormen, SAMPLERATE, ruisvloer), wachtMs * SAMPLERATE / 1000, bijBegin)
    }

    private fun bijPoging(uit: Drieklankuitslag) {
        val vraag = _stand.value.speelvraag ?: return
        when {
            uit.goed -> {
                verwerk(vraag.drieklank, goed = !vraag.mis)
                _stand.update { it.copy(speelvraag = vraag.copy(uitslag = uit)) }
                val nieuw = bak.volgende().vorm.drieklank
                luisterNaarVraag(1_600, { _stand.update { it.copy(speelvraag = Speelvraag(nieuw)) } }, nieuw)
            }
            else -> {
                // Twijfel telt niet als fout; de vraag blijft staan.
                _stand.update { it.copy(speelvraag = vraag.copy(uitslag = uit, mis = vraag.mis || !uit.twijfel)) }
                luisterNaarVraag(500)
            }
        }
    }

    fun slaVraagOver() {
        val vraag = _stand.value.speelvraag ?: return
        if (vraag.uitslag?.goed != true) verwerk(vraag.drieklank, goed = false)
        _stand.update { it.copy(speelvraag = Speelvraag(bak.volgende().vorm.drieklank)) }
        if (beurt != null) luisterNaarVraag(300)
    }

    fun stopSpeelquiz() {
        if (_stand.value.speelvraag == null) return
        beurt = null
        onderdelen.luisterpost.stop()
        _stand.update { it.copy(speelvraag = null) }
    }

    fun slaIjkingOver() = onderdelen.luisterpost.slaIjkingOver()
}

@Composable
fun HalsScherm(model: HalsModel, menu: @Composable RowScope.() -> Unit) {
    val stand by model.stand.collectAsStateWithLifecycle()
    val dag by model.dag.collectAsStateWithLifecycle()
    val motor by model.motor.collectAsStateWithLifecycle()
    val ijking by model.ijking.collectAsStateWithLifecycle()
    val fout by model.fout.collectAsStateWithLifecycle()
    val recht = rememberMicrofoonrecht(model.magLuisteren)
    LifecycleResumeEffect(Unit) { onPauseOrDispose { model.stopSpeelquiz() } }
    // De metronoom zou door de quiz heen tikken.
    LaunchedEffect(motor.bezig) { if (motor.bezig) model.stopSpeelquiz() }
    HalsInhoud(
        stand, taak = dag.week.drieklankTaak.takeIf { dag.sessie.actief == Bloksoort.DRIEKLANKEN }, ijking = ijking.takeIf { stand.speelvraag != null },
        fout = fout, menu = menu, bijModus = model::kiesModus, bijDrieklank = model::kiesDrieklank, bijGroep = model::kiesGroep,
        bijVorm = model::laatHoren, bijAntwoord = model::antwoord, bijVolgende = model::volgendeKijkvraag, bijSpeel = model::beginSpeelquiz,
        bijOver = model::slaVraagOver, bijStop = model::stopSpeelquiz, bijIjkingOver = model::slaIjkingOver,
        vraag = if (recht.verleend) null else ({ Microfoonvraag(recht, "De app noemt een drieklank en hoort of de drie noten klonken.") }),
    )
}

@Composable
fun HalsInhoud(
    stand: Halsstand,
    taak: String? = null,
    ijking: IjkFase? = null,
    fout: Boolean = false,
    menu: @Composable RowScope.() -> Unit = {},
    bijModus: (Halsmodus) -> Unit = {},
    bijDrieklank: (Drieklank) -> Unit = {},
    bijGroep: (Snarengroep) -> Unit = {},
    bijVorm: (Drieklankvorm) -> Unit = {},
    bijAntwoord: (String) -> Unit = {},
    bijVolgende: () -> Unit = {},
    bijSpeel: () -> Unit = {},
    bijOver: () -> Unit = {},
    bijStop: () -> Unit = {},
    bijIjkingOver: () -> Unit = {},
    vraag: (@Composable () -> Unit)? = null,
) {
    Column(Modifier.fillMaxSize()) {
        Houtkop("Hals", actie = menu)
        Row(Modifier.fillMaxSize().padding(start = 10.dp, end = Zijmarge, top = 14.dp, bottom = 10.dp), horizontalArrangement = Arrangement.spacedBy(16.dp)) {
            Hals(stand, Modifier.weight(0.5f).fillMaxHeight(), bijVorm)
            Column(Modifier.weight(0.5f).fillMaxHeight().verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(14.dp)) {
                if (taak != null && stand.modus == Halsmodus.LEREN) Text(taak, style = MaterialTheme.typography.titleMedium)
                Kiezer("Oefening", Halsmodus.entries, stand.modus, { it.naam }) { bijModus(it) }
                when (stand.modus) {
                    Halsmodus.LEREN -> Leren(stand, bijDrieklank, bijGroep, bijVorm)
                    Halsmodus.SPEELQUIZ -> Speelquiz(stand, ijking, fout, bijGroep, bijSpeel, bijOver, bijStop, bijIjkingOver, vraag)
                    Halsmodus.KIJKQUIZ -> Kijkquiz(stand, bijGroep, bijAntwoord, bijVolgende)
                }
            }
        }
    }
}

@Composable
private fun Hals(stand: Halsstand, modifier: Modifier, bijVorm: (Drieklankvorm) -> Unit) {
    when (stand.modus) {
        Halsmodus.LEREN -> Halsbeeld(
            stand.vormen, stand.gekozen, modifier,
            beschrijving = "Hals met ${stand.vormen.size} vormen van ${stand.drieklank.naam} op snaar ${stand.groep.naam}: ${stand.vormen.joinToString { it.fretnaam }}",
            bijTik = bijVorm,
        )
        Halsmodus.SPEELQUIZ -> {
            // De vorm pas laten zien als hij gespeeld is.
            val vorm = stand.speelvraag?.uitslag?.takeIf { it.goed }?.vorm
            Halsbeeld(listOfNotNull(vorm), vorm, modifier, beschrijving = vorm?.let { "Hals met vorm ${it.fretnaam}" } ?: "Lege hals", bijTik = {})
        }
        Halsmodus.KIJKQUIZ -> {
            val vraag = stand.kijkvraag
            val vorm = vraag?.vraag?.vorm
            Halsbeeld(
                listOfNotNull(vorm), vorm, modifier, grondtoonTonen = vraag?.antwoord != null,
                beschrijving = vorm?.let { "Vorm op snaar ${it.groep.naam}, frets ${it.fretnaam}" } ?: "Lege hals", bijTik = { if (vraag?.antwoord != null) bijVorm(it) },
            )
        }
    }
}

@Composable
private fun Snaarkeuze(stand: Halsstand, bijGroep: (Snarengroep) -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Text("Snaren", color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.labelMedium)
        Keuzerij(Snarengroep.entries, stand.groep, { it.naam }, bijKeuze = bijGroep)
    }
}

@Composable
private fun ColumnScope.Leren(stand: Halsstand, bijDrieklank: (Drieklank) -> Unit, bijGroep: (Snarengroep) -> Unit, bijVorm: (Drieklankvorm) -> Unit) {
    val drieklank = stand.drieklank
    Column {
        Text(drieklank.naam, style = MaterialTheme.typography.displayLarge)
        Text(drieklank.tonen.joinToString(" ") { Noot.naam(it) }, color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.titleLarge)
    }
    Kiezer("Grondtoon", (0..11).toList(), drieklank.grondtoon, { Noot.naam(it) }) { bijDrieklank(drieklank.copy(grondtoon = it)) }
    Keuzerij(listOf(false, true), drieklank.mineur, { if (it) "Mineur" else "Majeur" }) { bijDrieklank(drieklank.copy(mineur = it)) }
    Snaarkeuze(stand, bijGroep)
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Text("Tik op een vorm om hem te horen", color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.labelMedium)
        for (vorm in stand.vormen) {
            val aan = vorm == stand.gekozen
            val kleuren = MaterialTheme.colorScheme
            Surface(
                onClick = { bijVorm(vorm) }, shape = MaterialTheme.shapes.small, modifier = Modifier.fillMaxWidth(),
                color = if (aan) kleuren.primaryContainer else kleuren.surfaceContainer, contentColor = if (aan) kleuren.onPrimaryContainer else kleuren.onSurface,
            ) {
                Column(Modifier.heightIn(min = 52.dp).padding(horizontal = 14.dp, vertical = 6.dp), verticalArrangement = Arrangement.Center) {
                    Text(vorm.fretnaam, style = MaterialTheme.typography.titleLarge)
                    Text(vorm.omkering.naam, style = MaterialTheme.typography.labelMedium)
                }
            }
        }
    }
}

@Composable
private fun Score(score: Quizscore) {
    if (score.gedaan > 0) Text("${score.goed} van ${score.gedaan} goed", style = MaterialTheme.typography.titleMedium)
}

@Composable
private fun ColumnScope.Speelquiz(
    stand: Halsstand, ijking: IjkFase?, fout: Boolean, bijGroep: (Snarengroep) -> Unit, bijSpeel: () -> Unit, bijOver: () -> Unit, bijStop: () -> Unit,
    bijIjkingOver: () -> Unit, vraag: (@Composable () -> Unit)?,
) {
    val nu = stand.speelvraag
    if (nu == null) {
        Text("De app noemt een drieklank. Speel hem op snaar ${stand.groep.naam}, in een vorm die je zelf kiest: tegelijk of noot voor noot.")
        if (fout) Text("De microfoon doet het niet. Misschien gebruikt een andere app hem.")
        Snaarkeuze(stand, bijGroep)
        if (vraag != null) vraag() else Hoofdknop("Begin", Modifier.fillMaxWidth(), bijTik = bijSpeel)
        Score(stand.score)
        return
    }
    if (ijking != null) {
        Ijkkaart(ijking, bijOverslaan = bijIjkingOver)
    } else {
        Column(Modifier.semantics { liveRegion = LiveRegionMode.Polite }) {
            Text("Speel", color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.titleMedium)
            Text(nu.drieklank.naam, style = MaterialTheme.typography.displayLarge)
            Text("op snaar ${stand.groep.naam}", style = MaterialTheme.typography.titleMedium)
        }
        val uit = nu.uitslag
        Column(Modifier.heightIn(min = 120.dp).semantics { liveRegion = LiveRegionMode.Polite }, verticalArrangement = Arrangement.spacedBy(4.dp)) {
            when {
                uit == null -> Text("Ik luister.")
                uit.goed -> {
                    Text("Goed", color = MaterialTheme.colorScheme.primary, style = MaterialTheme.typography.headlineMedium)
                    Text("Vorm ${uit.vorm.fretnaam}, ${uit.vorm.omkering.naam}.")
                }
                uit.twijfel -> Text("Dat hoorde ik niet zeker. Speel hem nog eens.")
                else -> {
                    Text("Nog niet", style = MaterialTheme.typography.headlineMedium)
                    for (noot in uit.noten) Text(nootregel(noot))
                    Text("Probeer het nog eens.")
                }
            }
        }
    }
    Score(stand.score)
    if (ijking == null) Nevenknop("Andere vraag", Modifier.fillMaxWidth(), bijTik = bijOver)
    Nevenknop("Stop", Modifier.fillMaxWidth(), bijTik = bijStop)
}

private fun nootregel(noot: Klankoordeel): String = "${Noot.naam(noot.midi)}: " + when (noot.klinkt) {
    Klinkt.GOED -> "goed"
    Klinkt.DOF -> "niet gehoord"
    Klinkt.ANDERE_NOOT -> "klonk als ${noot.gehoord}"
    Klinkt.ONZEKER -> "niet zeker"
}

@Composable
private fun ColumnScope.Kijkquiz(stand: Halsstand, bijGroep: (Snarengroep) -> Unit, bijAntwoord: (String) -> Unit, bijVolgende: () -> Unit) {
    val nu = stand.kijkvraag ?: return
    Text("Welke drieklank is dit?", style = MaterialTheme.typography.headlineSmall)
    for (naam in nu.vraag.antwoorden) {
        val juist = nu.antwoord != null && naam == nu.vraag.goedeAntwoord
        val misgekozen = nu.antwoord == naam && !juist
        val kleuren = MaterialTheme.colorScheme
        Surface(
            onClick = { bijAntwoord(naam) }, enabled = nu.antwoord == null, shape = MaterialTheme.shapes.medium, modifier = Modifier.fillMaxWidth(),
            color = if (juist) kleuren.primary else kleuren.surfaceContainer,
            contentColor = if (juist) kleuren.onPrimary else if (misgekozen) kleuren.error else kleuren.onSurface,
        ) {
            Row(Modifier.heightIn(min = 60.dp).padding(horizontal = 16.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(naam, Modifier.weight(1f), style = MaterialTheme.typography.headlineMedium)
                if (juist) Icon(Iconen.Vink, "goede antwoord")
                if (misgekozen) Text("jouw keuze", style = MaterialTheme.typography.labelMedium)
            }
        }
    }
    if (nu.antwoord != null) {
        val vorm = nu.vraag.vorm
        Text(
            (if (nu.goed) "Goed. " else "Dit is ${nu.vraag.goedeAntwoord}. ") + "De grondtoon ligt op snaar ${vorm.groep.snaren[vorm.grondtoonPositie]}.",
            Modifier.semantics { liveRegion = LiveRegionMode.Polite },
        )
        Hoofdknop("Volgende", Modifier.fillMaxWidth(), bijTik = bijVolgende)
    }
    Score(stand.score)
    Snaarkeuze(stand, bijGroep)
}
