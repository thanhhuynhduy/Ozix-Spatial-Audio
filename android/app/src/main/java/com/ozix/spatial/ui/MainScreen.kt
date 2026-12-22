package com.ozix.spatial.ui

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.media3.common.util.UnstableApi
import com.ozix.spatial.audio.PlaybackCaptureService
import com.ozix.spatial.audio.SystemEqState
import com.ozix.spatial.dsp.OzixSettings
import kotlin.math.round

/** Hard zero-blur offset drop shadow matching tuckii.app neobrutalist cards & buttons. */
private fun Modifier.retroShadow(
    offset: Dp = 4.dp,
    cornerRadius: Dp = 14.dp,
    shadowColor: Color = OzixColors.Ink
): Modifier = drawBehind {
    val px = offset.toPx()
    val r = cornerRadius.toPx()
    drawRoundRect(
        color = shadowColor,
        topLeft = Offset(px, px),
        size = size,
        cornerRadius = CornerRadius(r, r)
    )
}

@UnstableApi
@Composable
fun MainScreen(
    viewModel: OzixViewModel,
    onPickAudioFile: () -> Unit,
    onStartCapture: () -> Unit,
    onStopCapture: () -> Unit
) {
    val settings by viewModel.settings.collectAsState()
    val route by viewModel.routeState.collectAsState()
    val captureStatus by viewModel.captureStatus.collectAsState()
    val skipSilent by viewModel.skipSilentChannels.collectAsState()
    val processingMode by viewModel.processingMode.collectAsState()
    val systemEqState by viewModel.systemEqState.collectAsState()
    var selectedTab by remember { mutableIntStateOf(0) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(OzixColors.Paper)
            .systemBarsPadding()
    ) {
        // Retro sticky-style header with thick bottom ink divider
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .background(OzixColors.Paper)
                .padding(horizontal = 16.dp, vertical = 12.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Box(
                        modifier = Modifier
                            .retroShadow(offset = 2.dp, cornerRadius = 10.dp)
                            .clip(RoundedCornerShape(10.dp))
                            .background(OzixColors.Razer)
                            .border(2.dp, OzixColors.Ink, RoundedCornerShape(10.dp))
                            .padding(horizontal = 10.dp, vertical = 6.dp)
                    ) {
                        Text(
                            "OZ",
                            fontFamily = OzixTitleFont,
                            color = OzixColors.Ink,
                            fontSize = 19.sp,
                            letterSpacing = 1.sp
                        )
                    }
                    Spacer(Modifier.width(10.dp))
                    Column {
                        Text(
                            "Ozix Spatial",
                            fontFamily = OzixTitleFont,
                            color = OzixColors.Ink,
                            fontSize = 28.sp,
                            letterSpacing = 0.8.sp
                        )
                        Text(
                            route.label,
                            fontFamily = OzixMonoFont,
                            color = OzixColors.Muted,
                            fontSize = 11.sp,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                }

                // Live status sticker pill
                val pillBg = if (route.autoBypassRecommended) OzixColors.WarnBg else OzixColors.Razer
                val pillText = if (route.autoBypassRecommended) "BYPASS" else "ACTIVE"
                Box(
                    modifier = Modifier
                        .retroShadow(offset = 2.dp, cornerRadius = 8.dp)
                        .clip(RoundedCornerShape(8.dp))
                        .background(pillBg)
                        .border(2.dp, OzixColors.Ink, RoundedCornerShape(8.dp))
                        .padding(horizontal = 9.dp, vertical = 4.dp)
                ) {
                    Text(
                        pillText,
                        fontFamily = OzixMonoFont,
                        color = OzixColors.Ink,
                        fontSize = 10.sp,
                        fontWeight = FontWeight.Bold,
                        letterSpacing = 0.8.sp
                    )
                }
            }

            Spacer(Modifier.height(12.dp))

            // Chunky retro action buttons
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                RetroButton(
                    text = "Play WAV / FLAC",
                    background = OzixColors.Razer,
                    modifier = Modifier.weight(1f),
                    onClick = onPickAudioFile
                )
                val isCapturing = captureStatus is PlaybackCaptureService.CaptureStatus.Active
                RetroButton(
                    text = if (isCapturing) "Stop Capture" else "Capture System",
                    background = if (isCapturing) OzixColors.ErrBg else OzixColors.Card,
                    modifier = Modifier.weight(1f),
                    onClick = { if (isCapturing) onStopCapture() else onStartCapture() }
                )
            }

            if (captureStatus is PlaybackCaptureService.CaptureStatus.Active &&
                (captureStatus as PlaybackCaptureService.CaptureStatus.Active).drmSuspected
            ) {
                Spacer(Modifier.height(10.dp))
                RetroAlert(
                    "DRM / SILENCE DETECTED — Current app may block AudioPlaybackCapture.",
                    OzixColors.WarnBg
                )
            } else if (captureStatus is PlaybackCaptureService.CaptureStatus.Error) {
                Spacer(Modifier.height(10.dp))
                RetroAlert(
                    (captureStatus as PlaybackCaptureService.CaptureStatus.Error).message,
                    OzixColors.ErrBg
                )
            }
        }

        HorizontalDivider(thickness = 2.5.dp, color = OzixColors.Ink)

        // Chunky pill tabs (zero Material ripple)
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .background(OzixColors.Paper)
                .padding(horizontal = 16.dp, vertical = 12.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            listOf("AUDIO", "EQ", "CALIBRATION").forEachIndexed { index, title ->
                val selected = selectedTab == index
                val bg = if (selected) OzixColors.Razer else OzixColors.Card
                Box(
                    contentAlignment = Alignment.Center,
                    modifier = Modifier
                        .weight(1f)
                        .then(if (selected) Modifier.retroShadow(offset = 3.dp, cornerRadius = 10.dp) else Modifier)
                        .clip(RoundedCornerShape(10.dp))
                        .background(bg)
                        .border(2.dp, OzixColors.Ink, RoundedCornerShape(10.dp))
                        .clickable(
                            interactionSource = remember { MutableInteractionSource() },
                            indication = null
                        ) { selectedTab = index }
                        .padding(vertical = 10.dp)
                ) {
                    Text(
                        title,
                        fontFamily = OzixTitleFont,
                        color = OzixColors.Ink,
                        fontSize = 15.sp,
                        letterSpacing = 1.sp,
                        maxLines = 1,
                        softWrap = false
                    )
                }
            }
        }

        // Scrollable card content
        Column(
            modifier = Modifier
                .weight(1f)
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp)
                .padding(bottom = 20.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            when (selectedTab) {
                0 -> AudioTab(settings, skipSilent, processingMode, systemEqState, viewModel)
                1 -> EqTab(settings, viewModel)
                2 -> CalibrationTab(settings, viewModel)
            }
        }
    }
}

@UnstableApi
@Composable
private fun AudioTab(
    settings: OzixSettings,
    skipSilent: Boolean,
    processingMode: Int,
    systemEqState: SystemEqState,
    vm: OzixViewModel
) {
    RetroSectionCard(
        badge = "SYSTEM EQ",
        title = "All Apps · DynamicsProcessing",
        headerColor = OzixColors.MintSoft
    ) {
        RetroSwitchRow("Enable System EQ (incl. DRM)", systemEqState.enabled) {
            vm.setSystemEqEnabled(it)
        }
        Spacer(Modifier.height(4.dp))
        Text(
            systemEqState.statusText,
            fontFamily = OzixMonoFont,
            color = if (systemEqState.enabled) OzixColors.Ink else OzixColors.Muted,
            fontSize = 11.sp
        )
    }

    RetroSectionCard(
        badge = "SPATIAL",
        title = "Virtual 7.1 Rendering",
        headerColor = OzixColors.RazerSoft
    ) {
        RetroSwitchRow("THX / 7.1 Spatial Audio", settings.spatialEnabled) {
            vm.updateSettings { s -> s.copy(spatialEnabled = it) }
        }
        Spacer(Modifier.height(8.dp))
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            RetroButton(
                text = "Classic (7.1)",
                background = if (processingMode == 0) OzixColors.Razer else OzixColors.Paper,
                shadowOffset = if (processingMode == 0) 3.dp else 1.dp,
                modifier = Modifier.weight(1f),
                onClick = { vm.setProcessingMode(0) }
            )
            RetroButton(
                text = "Music Mode",
                background = if (processingMode == 1) OzixColors.Razer else OzixColors.Paper,
                shadowOffset = if (processingMode == 1) 3.dp else 1.dp,
                modifier = Modifier.weight(1f),
                onClick = { vm.setProcessingMode(1) }
            )
        }
        Spacer(Modifier.height(8.dp))
        RetroSwitchRow("Skip Silent Channels (Battery)", skipSilent) {
            vm.setSkipSilentChannels(it)
        }
    }

    RetroSectionCard(
        badge = "ENHANCEMENTS",
        title = "THX 2.0.1.21 Curves",
        headerColor = OzixColors.LimeSoft
    ) {
        RetroSliderToggleRow("Bass Boost", settings.bassBoost, settings.bassBoostLevel, 0f..100f,
            onToggle = { v -> vm.updateSettings { it.copy(bassBoost = v) } },
            onValue = { v -> vm.updateSettings { it.copy(bassBoostLevel = v.toDouble()) } })
        RetroSliderToggleRow("Sound Normalization", settings.normalization, settings.normalizationLevel, 0f..100f,
            onToggle = { v -> vm.updateSettings { it.copy(normalization = v) } },
            onValue = { v -> vm.updateSettings { it.copy(normalizationLevel = v.toDouble()) } })
        RetroSliderToggleRow("Vocal Clarity", settings.vocalClarity, settings.vocalClarityLevel, 0f..100f,
            onToggle = { v -> vm.updateSettings { it.copy(vocalClarity = v) } },
            onValue = { v -> vm.updateSettings { it.copy(vocalClarityLevel = v.toDouble()) } })
    }

    RetroSectionCard(
        badge = "LEVELS",
        title = "Headroom & Protection",
        headerColor = OzixColors.BlueSoft
    ) {
        RetroSwitchRow("Auto EQ Headroom", settings.autoHeadroom) {
            vm.updateSettings { s -> s.copy(autoHeadroom = it) }
        }
        RetroLabeledSlider("Manual Preamp", settings.preampDb, -24f..0f, "dB") { v ->
            vm.updateSettings { it.copy(preampDb = (round(v * 2.0) / 2.0)) }
        }
        RetroLabeledSlider("Output Attenuation", settings.outputGainDb, -12f..0f, "dB") { v ->
            vm.updateSettings { it.copy(outputGainDb = (round(v * 2.0) / 2.0)) }
        }
    }
}

@UnstableApi
@Composable
private fun EqTab(settings: OzixSettings, vm: OzixViewModel) {
    RetroSectionCard(
        badge = "10-BAND EQ",
        title = "Graphic Equalizer",
        headerColor = OzixColors.RazerSoft
    ) {
        RetroSwitchRow("EQ Enabled", settings.enabled) {
            vm.updateSettings { s -> s.copy(enabled = it) }
        }
        Spacer(Modifier.height(8.dp))
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            RetroButton(
                text = "Music Preset",
                background = OzixColors.MintSoft,
                shadowOffset = 3.dp,
                modifier = Modifier.weight(1f),
                onClick = { vm.applyMusicPreset() }
            )
            RetroButton(
                text = "Flat",
                background = OzixColors.Paper,
                shadowOffset = 3.dp,
                modifier = Modifier.weight(1f),
                onClick = { vm.flattenEq() }
            )
        }
        Spacer(Modifier.height(12.dp))
        OzixSettings.FREQ_LABELS.forEachIndexed { idx, label ->
            RetroLabeledSlider("$label Hz", settings.gainsDb[idx], -12f..12f, "dB") { v ->
                val quantized = round(v * 2.0) / 2.0
                vm.updateSettings { s ->
                    s.copy(gainsDb = s.gainsDb.toMutableList().apply { set(idx, quantized) })
                }
            }
        }
    }
}

@UnstableApi
@Composable
private fun CalibrationTab(settings: OzixSettings, vm: OzixViewModel) {
    RetroSectionCard(
        badge = "7.1 CAL",
        title = "Channel Calibration",
        headerColor = OzixColors.BlueSoft
    ) {
        RetroSwitchRow("Center Reference (+4 dB FC)", settings.centerReference) {
            vm.updateSettings { s -> s.copy(centerReference = it) }
        }
        RetroLabeledSlider("Surround Distance", settings.distance, 0f..100f, "") { v ->
            vm.updateSettings { it.copy(distance = round(v.toDouble())) }
        }
        Spacer(Modifier.height(8.dp))
        RetroButton(
            text = "Reset Calibration",
            background = OzixColors.ErrBg,
            shadowOffset = 3.dp,
            modifier = Modifier.fillMaxWidth(),
            onClick = { vm.resetCalibration() }
        )
        Spacer(Modifier.height(12.dp))
        OzixSettings.CHANNEL_LABELS.forEachIndexed { idx, label ->
            RetroLabeledSlider(label, settings.channelGainsDb[idx], -12f..12f, "dB") { v ->
                val quantized = round(v * 2.0) / 2.0
                vm.updateSettings { s ->
                    s.copy(channelGainsDb = s.channelGainsDb.toMutableList().apply { set(idx, quantized) })
                }
            }
        }
    }
}

@Composable
private fun RetroSectionCard(
    badge: String,
    title: String,
    headerColor: Color,
    content: @Composable () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(end = 5.dp, bottom = 5.dp)
            .retroShadow(offset = 5.dp, cornerRadius = 18.dp)
            .clip(RoundedCornerShape(18.dp))
            .background(OzixColors.Card)
            .border(2.5.dp, OzixColors.Ink, RoundedCornerShape(18.dp))
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .background(headerColor)
                .padding(horizontal = 14.dp, vertical = 10.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                title,
                fontFamily = OzixTitleFont,
                color = OzixColors.Ink,
                fontSize = 19.sp,
                letterSpacing = 0.6.sp
            )
            Box(
                modifier = Modifier
                    .clip(RoundedCornerShape(6.dp))
                    .background(OzixColors.Card)
                    .border(1.5.dp, OzixColors.Ink, RoundedCornerShape(6.dp))
                    .padding(horizontal = 7.dp, vertical = 3.dp)
            ) {
                Text(
                    badge,
                    fontFamily = OzixMonoFont,
                    color = OzixColors.Ink,
                    fontSize = 9.sp,
                    fontWeight = FontWeight.Bold,
                    letterSpacing = 0.6.sp
                )
            }
        }
        HorizontalDivider(thickness = 2.dp, color = OzixColors.Ink)
        Column(modifier = Modifier.padding(14.dp)) {
            content()
        }
    }
}

@Composable
private fun RetroButton(
    text: String,
    background: Color,
    modifier: Modifier = Modifier,
    shadowOffset: Dp = 3.dp,
    onClick: () -> Unit
) {
    Box(
        contentAlignment = Alignment.Center,
        modifier = modifier
            .padding(end = shadowOffset, bottom = shadowOffset)
            .retroShadow(offset = shadowOffset, cornerRadius = 12.dp)
            .clip(RoundedCornerShape(12.dp))
            .background(background)
            .border(2.dp, OzixColors.Ink, RoundedCornerShape(12.dp))
            .clickable(
                interactionSource = remember { MutableInteractionSource() },
                indication = null,
                onClick = onClick
            )
            .padding(horizontal = 12.dp, vertical = 11.dp)
    ) {
        Text(
            text,
            fontFamily = OzixTitleFont,
            color = OzixColors.Ink,
            fontSize = 16.sp,
            letterSpacing = 0.8.sp,
            maxLines = 1,
            softWrap = false
        )
    }
}

@Composable
private fun RetroAlert(text: String, background: Color) {
    Box(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(10.dp))
            .background(background)
            .border(2.dp, OzixColors.Stamp, RoundedCornerShape(10.dp))
            .padding(horizontal = 12.dp, vertical = 8.dp)
    ) {
        Text(text, fontFamily = OzixMonoFont, color = OzixColors.Stamp, fontSize = 11.sp, fontWeight = FontWeight.Bold)
    }
}

/** Custom neobrutalist toggle switch — zero Material ripple, crisp ink border & hard shadow. */
@Composable
private fun RetroSwitch(
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit
) {
    val trackColor by animateColorAsState(
        targetValue = if (checked) OzixColors.Razer else OzixColors.TrackOff,
        animationSpec = tween(durationMillis = 120),
        label = "retroSwitchTrack"
    )
    val thumbOffset by animateDpAsState(
        targetValue = if (checked) 24.dp else 0.dp,
        animationSpec = tween(durationMillis = 120),
        label = "retroSwitchThumb"
    )

    Box(
        modifier = Modifier
            .padding(end = 2.dp, bottom = 2.dp)
            .size(width = 56.dp, height = 30.dp)
            .retroShadow(offset = 2.dp, cornerRadius = 8.dp)
            .clip(RoundedCornerShape(8.dp))
            .background(trackColor)
            .border(2.dp, OzixColors.Ink, RoundedCornerShape(8.dp))
            .clickable(
                interactionSource = remember { MutableInteractionSource() },
                indication = null
            ) { onCheckedChange(!checked) }
            .padding(4.dp)
    ) {
        Box(
            contentAlignment = Alignment.Center,
            modifier = Modifier
                .offset(x = thumbOffset)
                .size(width = 24.dp, height = 22.dp)
                .clip(RoundedCornerShape(5.dp))
                .background(if (checked) OzixColors.Card else OzixColors.Ink)
                .border(2.dp, OzixColors.Ink, RoundedCornerShape(5.dp))
        ) {
            if (checked) {
                Box(
                    modifier = Modifier
                        .size(width = 3.dp, height = 10.dp)
                        .background(OzixColors.Ink)
                )
            }
        }
    }
}

@Composable
private fun RetroSwitchRow(label: String, checked: Boolean, onChange: (Boolean) -> Unit) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 4.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Text(
            label,
            fontFamily = OzixDisplayFont,
            color = OzixColors.Ink,
            fontSize = 13.sp,
            fontWeight = FontWeight.SemiBold,
            modifier = Modifier.weight(1f).padding(end = 8.dp)
        )
        RetroSwitch(checked = checked, onCheckedChange = onChange)
    }
}

/** Custom retro hardware-fader slider — thick bordered track, offset shadow, square knob, zero ripple. */
@Composable
private fun RetroSlider(
    value: Float,
    valueRange: ClosedFloatingPointRange<Float>,
    onValueChange: (Float) -> Unit,
    enabled: Boolean = true
) {
    val span = (valueRange.endInclusive - valueRange.start).coerceAtLeast(1e-5f)
    val fraction = ((value - valueRange.start) / span).coerceIn(0f, 1f)
    var widthPx by remember { mutableIntStateOf(1) }

    fun updateFromX(x: Float) {
        val pad = 16f
        val usable = (widthPx - pad * 2f).coerceAtLeast(1f)
        val frac = ((x - pad) / usable).coerceIn(0f, 1f)
        onValueChange(valueRange.start + frac * span)
    }

    Box(
        modifier = Modifier
            .fillMaxWidth()
            .height(34.dp)
            .alpha(if (enabled) 1f else 0.45f)
            .onSizeChanged { widthPx = it.width }
            .then(
                if (enabled) {
                    Modifier
                        .pointerInput(valueRange) {
                            detectTapGestures { offset -> updateFromX(offset.x) }
                        }
                        .pointerInput(valueRange) {
                            detectHorizontalDragGestures { change, _ ->
                                change.consume()
                                updateFromX(change.position.x)
                            }
                        }
                } else Modifier
            )
    ) {
        Canvas(modifier = Modifier.fillMaxSize()) {
            val strokePx = 2.2.dp.toPx()
            val shadowPx = 2.dp.toPx()
            val trackH = 12.dp.toPx()
            val trackTop = (size.height - trackH) / 2f
            val corner = CornerRadius(6.dp.toPx(), 6.dp.toPx())
            val pad = 10.dp.toPx()
            val trackW = (size.width - pad * 2f).coerceAtLeast(1f)

            // Track hard offset shadow
            drawRoundRect(
                color = OzixColors.Ink,
                topLeft = Offset(pad + shadowPx, trackTop + shadowPx),
                size = Size(trackW, trackH),
                cornerRadius = corner
            )
            // Track background
            drawRoundRect(
                color = OzixColors.TrackOff,
                topLeft = Offset(pad, trackTop),
                size = Size(trackW, trackH),
                cornerRadius = corner
            )
            // Active Razer-green fill
            val fillW = (trackW * fraction).coerceIn(0f, trackW)
            if (fillW > 1f) {
                drawRoundRect(
                    color = if (enabled) OzixColors.Razer else OzixColors.Muted,
                    topLeft = Offset(pad, trackTop),
                    size = Size(fillW, trackH),
                    cornerRadius = corner
                )
            }
            // Track ink border
            drawRoundRect(
                color = OzixColors.Ink,
                topLeft = Offset(pad, trackTop),
                size = Size(trackW, trackH),
                cornerRadius = corner,
                style = Stroke(width = strokePx)
            )

            // Hardware fader knob
            val knobW = 20.dp.toPx()
            val knobH = 26.dp.toPx()
            val knobX = (pad + fillW - knobW / 2f).coerceIn(pad - 2.dp.toPx(), pad + trackW - knobW + 2.dp.toPx())
            val knobY = (size.height - knobH) / 2f
            val knobCorner = CornerRadius(5.dp.toPx(), 5.dp.toPx())

            drawRoundRect(
                color = OzixColors.Ink,
                topLeft = Offset(knobX + shadowPx, knobY + shadowPx),
                size = Size(knobW, knobH),
                cornerRadius = knobCorner
            )
            drawRoundRect(
                color = OzixColors.Card,
                topLeft = Offset(knobX, knobY),
                size = Size(knobW, knobH),
                cornerRadius = knobCorner
            )
            drawRoundRect(
                color = OzixColors.Ink,
                topLeft = Offset(knobX, knobY),
                size = Size(knobW, knobH),
                cornerRadius = knobCorner,
                style = Stroke(width = strokePx)
            )
            // Center grip notch on knob
            val cx = knobX + knobW / 2f
            drawLine(
                color = OzixColors.Ink,
                start = Offset(cx, knobY + 6.dp.toPx()),
                end = Offset(cx, knobY + knobH - 6.dp.toPx()),
                strokeWidth = 2.dp.toPx()
            )
        }
    }
}

@Composable
private fun RetroSliderToggleRow(
    label: String,
    enabled: Boolean,
    level: Double,
    range: ClosedFloatingPointRange<Float>,
    onToggle: (Boolean) -> Unit,
    onValue: (Float) -> Unit
) {
    Column(modifier = Modifier.fillMaxWidth().padding(vertical = 3.dp)) {
        RetroSwitchRow("$label (${level.toInt()})", enabled, onToggle)
        RetroSlider(value = level.toFloat(), valueRange = range, onValueChange = onValue, enabled = enabled)
    }
}

@Composable
private fun RetroLabeledSlider(
    label: String,
    value: Double,
    range: ClosedFloatingPointRange<Float>,
    unit: String,
    onValue: (Float) -> Unit
) {
    Column(modifier = Modifier.fillMaxWidth().padding(vertical = 2.dp)) {
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Text(label, fontFamily = OzixDisplayFont, color = OzixColors.InkSoft, fontSize = 12.sp, fontWeight = FontWeight.Bold)
            val formatted = if (unit.isEmpty()) String.format("%.0f", value) else String.format("%+.1f %s", value, unit)
            Box(
                modifier = Modifier
                    .clip(RoundedCornerShape(6.dp))
                    .background(OzixColors.Paper)
                    .border(1.5.dp, OzixColors.Ink, RoundedCornerShape(6.dp))
                    .padding(horizontal = 6.dp, vertical = 1.dp)
            ) {
                Text(formatted, fontFamily = OzixMonoFont, color = OzixColors.Ink, fontSize = 10.sp, fontWeight = FontWeight.Bold)
            }
        }
        RetroSlider(value = value.toFloat(), valueRange = range, onValueChange = onValue)
    }
}
