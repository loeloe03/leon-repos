package nl.gitaarapp.ui.onderdelen

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.PathFillType
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.addPathNodes
import androidx.compose.ui.unit.dp

/** Eigen lijniconen op een raster van 24, met één lijndikte. */
object Iconen {
    val Vandaag = lijn("Vandaag", "M4,6.5h16v13.5h-16z M4,10.5h16 M8,3.5v4.5 M16,3.5v4.5", vlak = "M10,13h4v4h-4z")
    val Patronen = lijn("Patronen", "M3,6h18 M3,12h18 M3,18h18", vlak = "M8,3.6a2.4,2.4 0,1 0,0.01 0z M15,9.6a2.4,2.4 0,1 0,0.01 0z M9.5,15.6a2.4,2.4 0,1 0,0.01 0z")
    val Hals = lijn("Hals", "M7,3v18 M17,3v18 M7,3h10 M7,9h10 M7,15h10 M7,21h10 M12,3v18", vlak = "M12,10a2.2,2.2 0,1 0,0.01 0z")
    val Schema = lijn("Schema", "M9.5,6h11 M9.5,12h11 M9.5,18h11", vlak = "M4.5,4.3a1.7,1.7 0,1 0,0.01 0z M4.5,10.3a1.7,1.7 0,1 0,0.01 0z M4.5,16.3a1.7,1.7 0,1 0,0.01 0z")
    val Logboek = lijn("Logboek", "M4,4v16h16.5 M7.5,15.5l4,-4.5 3.5,2.5 4.5,-6.5")
    val Meer = lijn("Meer", "", vlak = "M12,3.6a1.9,1.9 0,1 0,0.01 0z M12,10.1a1.9,1.9 0,1 0,0.01 0z M12,16.6a1.9,1.9 0,1 0,0.01 0z")
    val Terug = lijn("Terug", "M14.5,5l-7,7 7,7")
    val Microfoon = lijn("Microfoon", "M12,3.5a3,3 0,0 1,3 3v5a3,3 0,0 1,-6 0v-5a3,3 0,0 1,3 -3z M6,11.5a6,6 0,0 0,12 0 M12,17.5v3.5")
    val Weg = lijn("Verwijderen", "M5,7h14 M9.5,7v-2.5h5v2.5 M6.8,7l0.9,13h8.6l0.9,-13 M10.3,10.5v6 M13.7,10.5v6")
    val Kies = lijn("Kiezen", "M6,9.5l6,6 6,-6")
    val Vink = lijn("Klaar", "M5,12.5l4.8,4.8 9.2,-10.3")
    val Speel = lijn("Afspelen", "", vlak = "M8,5v14l11,-7z")
    val Bewaar = lijn("Exporteren", "M12,4v11 M7.5,10.8l4.5,4.5 4.5,-4.5 M5,19.5h14")

    private fun lijn(naam: String, streep: String, vlak: String = ""): ImageVector =
        ImageVector.Builder(naam, 24.dp, 24.dp, 24f, 24f).apply {
            val zwart = SolidColor(Color.Black)
            if (streep.isNotEmpty()) addPath(
                addPathNodes(streep), stroke = zwart, strokeLineWidth = 1.8f,
                strokeLineCap = StrokeCap.Round, strokeLineJoin = StrokeJoin.Round,
            )
            if (vlak.isNotEmpty()) addPath(addPathNodes(vlak), pathFillType = PathFillType.NonZero, fill = zwart)
        }.build()
}
