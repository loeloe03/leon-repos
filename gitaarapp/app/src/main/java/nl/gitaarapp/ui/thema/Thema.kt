package nl.gitaarapp.ui.thema

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.ExperimentalTextApi
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontVariation
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import nl.gitaarapp.R
import nl.gitaarapp.kern.luisteren.Oordeel
import nl.gitaarapp.kern.regels.Thema

/**
 * In deze bestanden wijzen de cijfers naar de vormen op gelijke hoogte (het lnum-onderdeel van het
 * lettertype zelf). Via fontFeatureSettings lukt dat niet: Android vormt een los getal apart.
 */
val ZillaSlab = FontFamily(
    Font(R.font.zilla_slab_semibold, FontWeight.SemiBold),
    Font(R.font.zilla_slab_bold, FontWeight.Bold),
)

@OptIn(ExperimentalTextApi::class)
private fun figtree(dikte: FontWeight) =
    Font(R.font.figtree, dikte, variationSettings = FontVariation.Settings(FontVariation.weight(dikte.weight)))

val Figtree = FontFamily(figtree(FontWeight.Normal), figtree(FontWeight.Medium), figtree(FontWeight.SemiBold), figtree(FontWeight.Bold))

/** Kleuren van het instrument zelf: gelijk in licht en donker, want hout blijft hout. */
object Hout {
    val Palissander = Color(0xFF4A1A24)
    val PalissanderDiep = Color(0xFF351019)
    val Vuren = Color(0xFFF6D490)
    val VurenLicht = Color(0xFFFFF1D6)
    val Inkt = Color(0xFF2B0E15)
    val Omwonden = Color(0xFFD6A15C)
    val Blank = Color(0xFFE9DFD3)
    val Turquoise = Color(0xFF3FD0C0)
}

/** Kleur van een oordeel op palissander. Er staat altijd ook een teken bij. */
val Oordeel.kleur: Color
    get() = when (this) {
        Oordeel.GOED -> Color(0xFF6FE3A5)
        Oordeel.VROEG -> Color(0xFF8FC7FF)
        Oordeel.LAAT -> Color(0xFFFFB454)
        Oordeel.ANDERE_NOOT -> Color(0xFFFF8FA3)
        Oordeel.GEMIST -> Color(0xFFFF6B5E)
        Oordeel.ONZEKER -> Color(0xFFCDBEB4)
    }

private val Licht = lightColorScheme(
    primary = Color(0xFF007A70),
    onPrimary = Color.White,
    primaryContainer = Color(0xFFBDE9E2),
    onPrimaryContainer = Color(0xFF00302C),
    secondary = Hout.Palissander,
    onSecondary = Hout.Vuren,
    secondaryContainer = Hout.Vuren,
    onSecondaryContainer = Color(0xFF3A121B),
    tertiary = Hout.Palissander,
    onTertiary = Hout.Vuren,
    background = Color(0xFFFFF6E3),
    onBackground = Hout.Inkt,
    surface = Color(0xFFFFF6E3),
    onSurface = Hout.Inkt,
    surfaceVariant = Color(0xFFF8E5C0),
    onSurfaceVariant = Color(0xFF68463F),
    surfaceContainerLowest = Color(0xFFFFFCF5),
    surfaceContainerLow = Color(0xFFFEF2DC),
    surfaceContainer = Color(0xFFFCEED4),
    surfaceContainerHigh = Color(0xFFF8E5C0),
    surfaceContainerHighest = Color(0xFFF5DEB2),
    outline = Color(0xFF8D6C5D),
    outlineVariant = Color(0xFFE0C79C),
    error = Color(0xFFA3261B),
    onError = Color.White,
)

private val Donker = darkColorScheme(
    primary = Hout.Turquoise,
    onPrimary = Color(0xFF00201D),
    primaryContainer = Color(0xFF0E4B45),
    onPrimaryContainer = Color(0xFFBDF3EC),
    secondary = Hout.Vuren,
    onSecondary = Color(0xFF3A121B),
    secondaryContainer = Hout.Palissander,
    onSecondaryContainer = Hout.Vuren,
    tertiary = Hout.Vuren,
    onTertiary = Color(0xFF3A121B),
    background = Color(0xFF180B0F),
    onBackground = Color(0xFFF6E6D2),
    surface = Color(0xFF180B0F),
    onSurface = Color(0xFFF6E6D2),
    surfaceVariant = Color(0xFF331C23),
    onSurfaceVariant = Color(0xFFD2B8AA),
    surfaceContainerLowest = Color(0xFF110709),
    surfaceContainerLow = Color(0xFF1F1014),
    surfaceContainer = Color(0xFF27151A),
    surfaceContainerHigh = Color(0xFF331C23),
    surfaceContainerHighest = Color(0xFF3F252D),
    outline = Color(0xFFA08077),
    outlineVariant = Color(0xFF4C2E36),
    error = Color(0xFFFFB4A6),
    onError = Color(0xFF5F1008),
)

private fun kop(grootte: Int, regel: Int, dikte: FontWeight = FontWeight.SemiBold) =
    TextStyle(fontFamily = ZillaSlab, fontWeight = dikte, fontSize = grootte.sp, lineHeight = regel.sp)

private fun tekst(grootte: Int, regel: Int, dikte: FontWeight = FontWeight.Normal) =
    TextStyle(fontFamily = Figtree, fontWeight = dikte, fontSize = grootte.sp, lineHeight = regel.sp)

private val Letters = Typography(
    displayLarge = kop(64, 66, FontWeight.Bold),
    displayMedium = kop(48, 50, FontWeight.Bold),
    displaySmall = kop(36, 40, FontWeight.Bold),
    headlineLarge = kop(32, 36),
    headlineMedium = kop(27, 32),
    headlineSmall = kop(23, 28),
    titleLarge = kop(21, 26),
    titleMedium = tekst(17, 23, FontWeight.SemiBold),
    titleSmall = tekst(15, 20, FontWeight.SemiBold),
    bodyLarge = tekst(17, 25),
    bodyMedium = tekst(16, 23),
    bodySmall = tekst(14, 20),
    labelLarge = tekst(16, 20, FontWeight.SemiBold),
    labelMedium = tekst(14, 18, FontWeight.Medium),
    labelSmall = tekst(13, 17, FontWeight.Medium),
)

private val Vormen = Shapes(
    extraSmall = RoundedCornerShape(6.dp),
    small = RoundedCornerShape(8.dp),
    medium = RoundedCornerShape(12.dp),
    large = RoundedCornerShape(16.dp),
    extraLarge = RoundedCornerShape(24.dp),
)

@Composable
fun isDonker(keuze: Thema): Boolean = when (keuze) {
    Thema.SYSTEEM -> isSystemInDarkTheme()
    Thema.LICHT -> false
    Thema.DONKER -> true
}

@Composable
fun GitaarThema(donker: Boolean, inhoud: @Composable () -> Unit) {
    MaterialTheme(colorScheme = if (donker) Donker else Licht, typography = Letters, shapes = Vormen, content = inhoud)
}
