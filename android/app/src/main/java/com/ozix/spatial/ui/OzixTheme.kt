package com.ozix.spatial.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.ExperimentalTextApi
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontVariation
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp
import com.ozix.spatial.R

/**
 * Retro-print / neobrutalist palette inspired by tuckii.app,
 * tuned with Razer's signature electric green (#44D62C).
 * Fonts bundled from Google Fonts (full Vietnamese Unicode support):
 *   - Space Grotesk (variable weight via FontVariation): geometric retro-modern UI & headings
 *   - Space Mono: hardware audio readout / badges / dB values
 */
val OzixTitleFont = FontFamily(
    Font(R.font.american_captain, FontWeight.Normal),
    Font(R.font.american_captain, FontWeight.Bold),
    Font(R.font.american_captain, FontWeight.ExtraBold)
)

@OptIn(ExperimentalTextApi::class)
val OzixDisplayFont = FontFamily(
    Font(R.font.space_grotesk, FontWeight.Normal, variationSettings = FontVariation.Settings(FontVariation.weight(400))),
    Font(R.font.space_grotesk, FontWeight.Medium, variationSettings = FontVariation.Settings(FontVariation.weight(500))),
    Font(R.font.space_grotesk, FontWeight.SemiBold, variationSettings = FontVariation.Settings(FontVariation.weight(600))),
    Font(R.font.space_grotesk, FontWeight.Bold, variationSettings = FontVariation.Settings(FontVariation.weight(700))),
    Font(R.font.space_grotesk, FontWeight.ExtraBold, variationSettings = FontVariation.Settings(FontVariation.weight(700)))
)

val OzixMonoFont = FontFamily(
    Font(R.font.space_mono_regular, FontWeight.Normal),
    Font(R.font.space_mono_bold, FontWeight.Bold)
)

object OzixColors {
    val Paper = Color(0xFFFFFBF1)
    val Card = Color(0xFFFFFFFF)
    val TrackOff = Color(0xFFEFEBE1)
    val Ink = Color(0xFF161714)
    val InkSoft = Color(0xFF4A4840)
    val Muted = Color(0xFF5A584F)

    // Razer signature green accents
    val Razer = Color(0xFF44D62C)
    val RazerSoft = Color(0xFFC8F5BE)
    val Mint = Color(0xFF06D6A0)
    val MintSoft = Color(0xFFD2F4E3)
    val LimeSoft = Color(0xFFE1F9D4)
    val BlueSoft = Color(0xFFDCEFF8)
    val Stamp = Color(0xFFC8203F)
    val WarnBg = Color(0xFFFFF1C2)
    val ErrBg = Color(0xFFFFDCE7)
}

private val OzixRetroRazerScheme = lightColorScheme(
    primary = OzixColors.Razer,
    onPrimary = OzixColors.Ink,
    secondary = OzixColors.Mint,
    onSecondary = OzixColors.Ink,
    background = OzixColors.Paper,
    onBackground = OzixColors.Ink,
    surface = OzixColors.Card,
    onSurface = OzixColors.Ink,
    outline = OzixColors.Ink,
    error = OzixColors.Stamp
)

private val OzixTypography = Typography(
    displaySmall = TextStyle(fontFamily = OzixDisplayFont, fontWeight = FontWeight.ExtraBold, fontSize = 28.sp, letterSpacing = (-1.0).sp),
    headlineSmall = TextStyle(fontFamily = OzixDisplayFont, fontWeight = FontWeight.ExtraBold, fontSize = 22.sp, letterSpacing = (-0.6).sp),
    titleMedium = TextStyle(fontFamily = OzixDisplayFont, fontWeight = FontWeight.Bold, fontSize = 15.sp, letterSpacing = (-0.2).sp),
    bodyLarge = TextStyle(fontFamily = OzixDisplayFont, fontWeight = FontWeight.Medium, fontSize = 14.sp),
    bodyMedium = TextStyle(fontFamily = OzixDisplayFont, fontWeight = FontWeight.Medium, fontSize = 13.sp),
    bodySmall = TextStyle(fontFamily = OzixDisplayFont, fontWeight = FontWeight.Normal, fontSize = 12.sp),
    labelLarge = TextStyle(fontFamily = OzixDisplayFont, fontWeight = FontWeight.Bold, fontSize = 13.sp),
    labelMedium = TextStyle(fontFamily = OzixMonoFont, fontWeight = FontWeight.Bold, fontSize = 10.sp, letterSpacing = 0.6.sp),
    labelSmall = TextStyle(fontFamily = OzixMonoFont, fontWeight = FontWeight.Bold, fontSize = 9.sp, letterSpacing = 0.6.sp)
)

@Composable
fun OzixTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = OzixRetroRazerScheme,
        typography = OzixTypography,
        content = content
    )
}
