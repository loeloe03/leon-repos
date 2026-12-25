package nl.gitaarapp.ui.schermen

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.State
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.animation.core.withInfiniteAnimationFrameNanos
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.launch
import nl.gitaarapp.Onderdelen
import nl.gitaarapp.audio.Eindrapport
import nl.gitaarapp.audio.Motorfase
import nl.gitaarapp.audio.Motorstand
import nl.gitaarapp.audio.Nootplek
import nl.gitaarapp.audio.Oefenmotor
import nl.gitaarapp.audio.Speelpositie
import nl.gitaarapp.audio.Uitgang
import nl.gitaarapp.kern.inhoud.Akkoord
import nl.gitaarapp.kern.inhoud.Akkoordschema
import nl.gitaarapp.kern.inhoud.Akkoordschemas
import nl.gitaarapp.kern.inhoud.Patronen
import nl.gitaarapp.kern.inhoud.Patroon
import nl.gitaarapp.kern.inhoud.Stap
import nl.gitaarapp.kern.luisteren.IjkFase
import nl.gitaarapp.kern.luisteren.NootOordeel
import nl.gitaarapp.kern.luisteren.Oordeel
import nl.gitaarapp.kern.luisteren.Ronde
import nl.gitaarapp.kern.maat.Geluidskeuze
import nl.gitaarapp.kern.regels.Oefenstukje
import nl.gitaarapp.kern.regels.Tempotrap
import nl.gitaarapp.kern.regels.Verbeterpunt
import nl.gitaarapp.kern.regels.Voorkeuren
import nl.gitaarapp.oefenen.Oefenkeuze
import nl.gitaarapp.ui.onderdelen.Akkoorddiagram
import nl.gitaarapp.ui.onderdelen.Deel
import nl.gitaarapp.ui.onderdelen.Hoofdknop
import nl.gitaarapp.ui.onderdelen.Houtkop
import nl.gitaarapp.ui.onderdelen.Ijkkaart
import nl.gitaarapp.ui.onderdelen.Kaart
import nl.gitaarapp.ui.onderdelen.Keuzerij
import nl.gitaarapp.ui.onderdelen.Kiezer
import nl.gitaarapp.ui.onderdelen.Nevenknop
import nl.gitaarapp.ui.onderdelen.Schakelregel
import nl.gitaarapp.ui.onderdelen.Snarenpaneel
import nl.gitaarapp.ui.onderdelen.Stapper
import nl.gitaarapp.ui.onderdelen.Zijmarge
import nl.gitaarapp.ui.onderdelen.oordeelteken
import nl.gitaarapp.ui.onderdelen.rememberMicrofoonrecht
import nl.gitaarapp.ui.thema.Hout
import kotlin.math.abs
import kotlin.math.roundToInt

class PatronenModel(private val onderdelen: Onderdelen) : ViewModel() {
    val motor = onderdelen.motor
    val regie = onderdelen.regie
    val ijking = onderdelen.luisterpost.ijking
    val voorkeuren = onderdelen.bewaarplaats.voorkeuren
    val uitgang = onderdelen.uitgang
    val magLuisteren = onderdelen.microfoonMag

    /** Een andere instelling geldt vanaf de volgende Start; wat er loopt stopt dan. */
    fun wijzig(verandering: (Voorkeuren) -> Voorkeuren) {
        motor.stop()
        viewModelScope.launch { onderdelen.bewaarplaats.wijzig(verandering) }
    }

    fun slaIjkingOver() = onderdelen.luisterpost.slaIjkingOver()
}

@Composable
fun PatronenScherm(model: PatronenModel, menu: @Composable RowScope.() -> Unit, naarIjken: () -> Unit) {
    val keuze by model.regie.keuze.collectAsStateWithLifecycle()
    val motor by model.motor.stand.collectAsStateWithLifecycle()
    val oordelen by model.motor.oordelen.collectAsStateWithLifecycle()
    val ronde by model.motor.ronde.collectAsStateWithLifecycle()
    val rapport by model.motor.eindrapport.collectAsStateWithLifecycle()
    val melding by model.motor.melding.collectAsStateWithLifecycle()
    val ijking by model.ijking.collectAsStateWithLifecycle()
    val voorkeuren by model.voorkeuren.collectAsStateWithLifecycle()
    val uitgang by model.uitgang.collectAsStateWithLifecycle()
    val recht = rememberMicrofoonrecht(model.magLuisteren)
    // Een losse metronoom hoort niet bij dit scherm.
    val hier = motor.opdracht?.patroon != null
    val positie = rememberPositie(model.motor, motor.fase == Motorfase.SPEELT && hier)

    PatronenInhoud(
        keuze = keuze,
        motor = if (hier) motor else Motorstand(bpm = motor.bpm),
        positie = positie,
        oordelen = oordelen,
        ronde = ronde,
        rapport = rapport,
        melding = melding,
        ijking = ijking.takeIf { hier },
        voorkeuren = voorkeuren ?: Voorkeuren(),
        uitgang = uitgang,
        magLuisteren = recht.verleend,
        microfoonGeweigerd = recht.definitiefGeweigerd,
        menu = menu,
        bijPatroon = model.regie::kiesPatroon,
        bijSchema = model.regie::kiesSchema,
        bijDoel = model.regie::zetDoel,
        bijVoorkeur = model::wijzig,
        bijLuisteren = { aan ->
            if (aan) recht.metMicrofoon { model.wijzig { it.copy(luisteren = true) } } else model.wijzig { it.copy(luisteren = false) }
        },
        bijStukje = model.regie::oefenStukje,
        bijHeelPatroon = model.regie::heelPatroon,
        bijIjkingOver = model::slaIjkingOver,
        naarIjken = naarIjken,
        bijMeldingWeg = model.motor::wisMelding,
        bijRapportWeg = model.motor::wisEindrapport,
    )
}

/** De afgespeelde positie, elk beeldje opnieuw uit de audio-engine gelezen. */
@Composable
fun rememberPositie(motor: Oefenmotor, speelt: Boolean): State<Speelpositie?> {
    val positie = remember { mutableStateOf<Speelpositie?>(null) }
    LaunchedEffect(motor, speelt) {
        positie.value = null
        while (speelt) withInfiniteAnimationFrameNanos { positie.value = motor.positie() }
    }
    return positie
}

@Composable
fun PatronenInhoud(
    keuze: Oefenkeuze,
    motor: Motorstand,
    positie: State<Speelpositie?>,
    oordelen: Map<Nootplek, NootOordeel>,
    ronde: Ronde?,
    rapport: Eindrapport?,
    melding: String?,
    ijking: IjkFase?,
    voorkeuren: Voorkeuren,
    uitgang: Uitgang,
    magLuisteren: Boolean,
    microfoonGeweigerd: Boolean = false,
    menu: @Composable RowScope.() -> Unit = {},
    bijPatroon: (Patroon) -> Unit = {},
    bijSchema: (Akkoordschema) -> Unit = {},
    bijDoel: (Int) -> Unit = {},
    bijVoorkeur: ((Voorkeuren) -> Voorkeuren) -> Unit = {},
    bijLuisteren: (Boolean) -> Unit = {},
    bijStukje: (Oefenstukje) -> Unit = {},
    bijHeelPatroon: () -> Unit = {},
    bijIjkingOver: () -> Unit = {},
    naarIjken: () -> Unit = {},
    bijMeldingWeg: () -> Unit = {},
    bijRapportWeg: () -> Unit = {},
) {
    val akkoorden = keuze.akkoorden
    val maat by remember { derivedStateOf { positie.value?.maat } }
    val plek = maat?.let { maxOf(it, 0) % akkoorden.size }
    val akkoord = akkoorden[plek ?: 0]
    val luistert = motor.opdracht?.luisterwijze != null
    val luisterenAan = voorkeuren.luisteren && magLuisteren

    Column(Modifier.fillMaxSize()) {
        Column(Modifier.fillMaxWidth().background(Hout.Palissander)) {
            Houtkop("${keuze.patroon.nr}. ${keuze.patroon.naam}", actie = menu)
            Maatregel(akkoord, plek?.let { akkoorden[(it + 1) % akkoorden.size] }?.takeIf { akkoorden.size > 1 }, positie)
            Snarenpaneel(keuze.patroon, akkoord, oordelen, { positie.value })
        }
        Column(
            Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = Zijmarge, vertical = 14.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            if (ijking != null) Ijkkaart(ijking, bijOverslaan = bijIjkingOver)
            if (melding != null) Kaart(Modifier.semantics { liveRegion = LiveRegionMode.Polite }, nadruk = true) {
                Text(melding)
                Nevenknop("Oké", bijTik = bijMeldingWeg)
            }
            if (rapport != null && !motor.bezig) Rapportkaart(rapport, keuze.stukje != null, bijStukje, bijRapportWeg)
            keuze.stukje?.let { stukje ->
                Kaart {
                    Text("Je oefent één maat met ${stukje.akkoord}, rond tel ${Stap.telnaam(stukje.stap)}.")
                    Nevenknop("Terug naar het hele patroon", bijTik = bijHeelPatroon)
                }
            }
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                akkoorden.forEachIndexed { i, a -> Akkoorddiagram(a, Modifier.weight(1f, fill = false).widthIn(max = 124.dp), actief = i == plek) }
            }
            if (motor.bezig) {
                if (luistert && ijking == null) Luisterstand(ronde, bijStukje) else if (!luistert) Text(keuze.patroon.tip, style = MaterialTheme.typography.bodyLarge)
            } else {
                Instellingen(
                    keuze, voorkeuren, uitgang, luisterenAan, microfoonGeweigerd,
                    bijPatroon, bijSchema, bijDoel, bijVoorkeur, bijLuisteren, naarIjken,
                )
            }
            Spacer(Modifier.height(8.dp))
        }
    }
}

/** Akkoord en tel, zo groot dat je ze vanaf een lessenaar leest. */
@Composable
private fun Maatregel(akkoord: Akkoord, hierna: Akkoord?, positie: State<Speelpositie?>) {
    val stap by remember { derivedStateOf { positie.value?.stap } }
    val aftellen by remember { derivedStateOf { positie.value?.aftellen == true } }
    Row(
        Modifier.fillMaxWidth().height(80.dp).padding(horizontal = Zijmarge),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(akkoord.naam, color = Hout.Vuren, style = MaterialTheme.typography.displayLarge)
        Spacer(Modifier.size(14.dp))
        if (hierna != null) Text("hierna ${hierna.naam}", color = Hout.Vuren.copy(alpha = 0.8f), style = MaterialTheme.typography.titleMedium)
        Spacer(Modifier.weight(1f))
        val nu = stap
        if (nu == null) {
            Column(horizontalAlignment = Alignment.End) {
                Text("p duim, i wijs, m middel", color = Hout.Vuren.copy(alpha = 0.85f), style = MaterialTheme.typography.bodySmall)
                Text("getal is de fret", color = Hout.Vuren.copy(alpha = 0.85f), style = MaterialTheme.typography.bodySmall)
            }
        } else {
            if (aftellen) Text("aftellen ", color = Hout.Vuren, style = MaterialTheme.typography.titleMedium)
            Text(
                "${nu / 2 + 1}", Modifier.clearAndSetSemantics { },
                color = Hout.Turquoise, style = MaterialTheme.typography.displayLarge,
            )
        }
    }
}

@Composable
private fun Luisterstand(ronde: Ronde?, bijStukje: (Oefenstukje) -> Unit) {
    if (ronde == null) {
        Legenda()
        return
    }
    Kaart(Modifier.semantics { liveRegion = LiveRegionMode.Polite }) {
        val procent = ronde.rapport.percentageGoed
        Text(
            if (procent == null) "Ronde ${ronde.nr + 1}: niets zeker te horen" else "Ronde ${ronde.nr + 1}: ${procent.roundToInt()}% goed",
            style = MaterialTheme.typography.headlineSmall,
        )
        Verbeterregel(ronde.verbeterpunt, procent)
        when {
            ronde.volgendeBpm > ronde.bpm -> Text("Het tempo gaat naar ${ronde.volgendeBpm} bpm.")
            ronde.volgendeBpm < ronde.bpm -> Text("Rustiger: het tempo gaat naar ${ronde.volgendeBpm} bpm.")
        }
        ronde.verbeterpunt?.stukje?.let { stukje -> Nevenknop("Oefen dit stukje") { bijStukje(stukje) } }
    }
    Legenda()
}

@Composable
private fun Verbeterregel(punt: Verbeterpunt?, procent: Double?) {
    Text(
        when {
            punt != null -> punt.tekst
            procent == null -> "Leg de telefoon dichter bij het klankgat of speel iets harder."
            else -> "Geen duidelijk zwak punt. Houd dit vast."
        },
        style = MaterialTheme.typography.bodyLarge,
    )
}

@Composable
private fun Rapportkaart(eind: Eindrapport, opStukje: Boolean, bijStukje: (Oefenstukje) -> Unit, bijWeg: () -> Unit) {
    val r = eind.rapport
    Kaart(nadruk = true) {
        val procent = r.percentageGoed
        if (procent == null) {
            Text("Niets zeker te beoordelen", style = MaterialTheme.typography.headlineSmall)
        } else {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                Text("${procent.roundToInt()}%", style = MaterialTheme.typography.displayMedium)
                Text("van ${r.beoordeeld} noten goed" + if (r.onzeker > 0) ". ${r.onzeker} onzeker, die tellen niet mee." else ".", Modifier.weight(1f))
            }
        }
        r.gemiddeldeAfwijkingMs?.let { Text(timing(it)) }
        val zwak = listOfNotNull(r.zwaksteStap?.let { "tel ${Stap.telnaam(it)}" }, r.zwaksteAkkoord?.let { "akkoord $it" })
        if (zwak.isNotEmpty()) Text("Lastigst: ${zwak.joinToString(" en ")}.")
        Verbeterregel(eind.verbeterpunt, procent)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            eind.verbeterpunt?.stukje?.takeIf { !opStukje }?.let { stukje -> Hoofdknop("Oefen dit stukje") { bijStukje(stukje) } }
            TextButton(bijWeg, Modifier.height(54.dp)) { Text("Sluiten") }
        }
    }
}

internal fun timing(ms: Double): String {
    val rond = abs(ms).roundToInt()
    return if (rond < 10) "Je timing klopt gemiddeld." else "Gemiddeld $rond ms te ${if (ms < 0) "vroeg" else "laat"}."
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Legenda() {
    FlowRow(horizontalArrangement = Arrangement.spacedBy(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        for (oordeel in Oordeel.entries) Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            Canvas(Modifier.size(24.dp)) { oordeelteken(oordeel, center, 10.dp.toPx()) }
            Text(oordeel.naam, style = MaterialTheme.typography.labelMedium)
        }
    }
}

@Composable
private fun Instellingen(
    keuze: Oefenkeuze,
    voorkeuren: Voorkeuren,
    uitgang: Uitgang,
    luisterenAan: Boolean,
    microfoonGeweigerd: Boolean,
    bijPatroon: (Patroon) -> Unit,
    bijSchema: (Akkoordschema) -> Unit,
    bijDoel: (Int) -> Unit,
    bijVoorkeur: ((Voorkeuren) -> Voorkeuren) -> Unit,
    bijLuisteren: (Boolean) -> Unit,
    naarIjken: () -> Unit,
) {
    Text(keuze.patroon.tip, style = MaterialTheme.typography.bodyLarge)
    Kiezer("Patroon", Patronen.alle, keuze.patroon, { "${it.nr}. ${it.naam}" }, bijKeuze = bijPatroon)
    Kiezer("Akkoorden, één per maat", Akkoordschemas.alle, keuze.schema, { it.naam }, bijKeuze = bijSchema)

    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Schakelregel(
            "Luisteren",
            when {
                microfoonGeweigerd -> "De microfoon staat uit bij Rechten in de instellingen van je telefoon."
                !luisterenAan -> "De app hoort je spelen en zegt per noot hoe het ging."
                uitgang.koptelefoon -> "Je hoort de tik in je ${uitgang.naam.lowercase()}. De gitaarklank staat uit."
                else -> "Zonder koptelefoon hoor je alleen het aftellen. Daarna speel je op de lijn."
            },
            luisterenAan, bijWissel = bijLuisteren,
        )
        if (luisterenAan && uitgang.bluetooth) {
            Text("Bluetooth loopt achter en schommelt. Bedraad of USB-C is hiervoor beter.", style = MaterialTheme.typography.bodySmall)
        }
        if (luisterenAan && uitgang.sleutel !in voorkeuren.vertragingMs) {
            Text(
                "De vertraging van je ${uitgang.naam.lowercase()} is nog niet geijkt. Daardoor kan vroeg of laat er een vast stukje naast zitten.",
                style = MaterialTheme.typography.bodySmall,
            )
            Nevenknop("Vertraging ijken", bijTik = naarIjken)
        }
    }

    Deel("Geluid") {
        Keuzerij(Geluidskeuze.entries, voorkeuren.geluid, { it.naam }, actief = !luisterenAan) { bijVoorkeur { v -> v.copy(geluid = it) } }
        if (luisterenAan) Text("Tijdens het luisteren klinkt alleen de tik.", style = MaterialTheme.typography.bodySmall)
    }

    Deel("Tempotrap") {
        Schakelregel(
            "Tempo stap voor stap omhoog",
            if (luisterenAan) "Alleen omhoog als minstens 85% goed is, en omlaag onder 60%." else null,
            voorkeuren.trapAan,
        ) { bijVoorkeur { v -> v.copy(trapAan = it) } }
        if (voorkeuren.trapAan) {
            Keuzerij(Tempotrap.STAPPEN, voorkeuren.trapStap, { "+$it bpm" }) { bijVoorkeur { v -> v.copy(trapStap = it) } }
            Keuzerij(Tempotrap.MATEN, voorkeuren.trapMaten, { "na $it maten" }) { bijVoorkeur { v -> v.copy(trapMaten = it) } }
            Stapper("tot ${keuze.doelBpm} bpm", "Doel") { bijDoel(keuze.doelBpm + 2 * it) }
        }
    }
}
