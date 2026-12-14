package com.alemser.mr780.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.alemser.mr780.amp.Amp
import com.alemser.mr780.amp.AmpState
import com.alemser.mr780.amp.Heat
import com.alemser.mr780.amp.Journal
import com.alemser.mr780.amp.Limits
import com.alemser.mr780.amp.Owner
import com.alemser.mr780.amp.Rail
import com.alemser.mr780.amp.SUPPLY_LOW_V
import com.alemser.mr780.amp.Supply
import com.alemser.mr780.amp.TemperatureLog
import com.alemser.mr780.amp.heat
import com.alemser.mr780.amp.hours
import com.alemser.mr780.amp.rail
import com.alemser.mr780.amp.shares
import kotlinx.coroutines.launch
import java.io.IOException
import java.util.Locale

/**
 * The valves' own page, what a valve amp's owner wants and the amp never tells: how long these valves have glowed
 * and how often they started cold (both wear them), the heat inside the amp over the last day with the limits it is
 * held to, the standby supply as the board measures it, and where the listening hours went. The journal comes from the bridge (journal.py), so it counts with no
 * phone around.
 */
@Composable
fun ValvesScreen(
    amp: Amp,
    state: AmpState?,
    owner: Owner,
    alerts: Boolean,
    onAlerts: (Boolean) -> Unit,
    modifier: Modifier = Modifier,
    preset: Triple<Journal, TemperatureLog?, Supply?>? = null,
) {
    var journal by remember { mutableStateOf(preset?.first) }
    var log by remember { mutableStateOf(preset?.second) }
    var supply by remember { mutableStateOf(preset?.third) }
    var error by remember { mutableStateOf<String?>(null) }
    var confirm by remember { mutableStateOf(false) }
    var estimating by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    LaunchedEffect(owner) {
        if (preset != null) return@LaunchedEffect
        try {
            journal = owner.routes.journal()
            if (amp.hasTemperature) log = owner.routes.temperature()
        } catch (e: IOException) {
            error = e.message
        }
        if (amp.hasTemperature) {
            try {
                supply = owner.routes.supply()
            } catch (_: IOException) {
                // A bridge with the sensor and no GET /board yet (firmware before 2026-12-14): the page goes without.
            }
        }
    }
    val limits = owner.settings?.temperature ?: Limits()

    Column(
        modifier.verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 18.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Title("Valves")
        Glass(Modifier.fillMaxWidth()) {
            Row(Modifier.padding(18.dp), verticalAlignment = Alignment.CenterVertically) {
                Valves(valveHeat(state), Modifier.width(116.dp).height(118.dp))
                Spacer(Modifier.width(18.dp))
                Column(verticalArrangement = Arrangement.spacedBy(3.dp)) {
                    Print("These valves", color = Panel.PrintDim)
                    Big(journal?.let { hours(it.valvesS) } ?: "– –")
                    Print(journal?.let { "${it.valveColdStarts} cold starts" } ?: "", color = Panel.PrintDim)
                    Spacer(Modifier.height(6.dp))
                    Print("The amp, in all", color = Panel.PrintDim)
                    Text(journal?.let { "${hours(it.onS)} · ${it.coldStarts} starts" } ?: "", style = body(Panel.Print))
                }
            }
        }
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
            TextButton(onClick = { estimating = true }, enabled = journal != null) { Print("Earlier use", size = 11.sp) }
            TextButton(onClick = { confirm = true }, enabled = journal != null) { Print("New valves fitted", size = 11.sp) }
        }

        if (amp.hasTemperature) {
            Section("Inside the amp")
            Thermal(state?.temperatureC, limits, log)
            LimitSteppers(limits, enabled = owner.settings != null && !owner.saving, onChange = owner::limits)
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text("Tell me when it runs hot", style = body(Panel.Print))
                    Text("A notification, even with the app closed", style = body(Panel.PrintDim, 12))
                }
                Switch(alerts, onAlerts, colors = SwitchDefaults.colors(
                    checkedThumbColor = Panel.Chassis, checkedTrackColor = Panel.ValveHot,
                    uncheckedThumbColor = Panel.PrintDim, uncheckedTrackColor = Panel.Glass, uncheckedBorderColor = Panel.GlassEdge,
                ))
            }
        } else {
            Section("Inside the amp")
            Text("The temperature comes with the interposer board: its sensor sits between the heatsink and the toroid.",
                style = body(Panel.PrintDim, 13))
        }

        supply?.takeIf { it.nowV != null }?.let {
            Section("Standby supply")
            SupplyGauge(it)
        }

        val listened = journal?.let(::shares).orEmpty()
        if (listened.isNotEmpty()) {
            Section("Where the hours went")
            listened.take(MAX_SHARES).forEach { (id, seconds, share) ->
                val original = amp.inputs.firstOrNull { it.id == id }?.name ?: id
                ShareBar(owner.nameOf(id, original), hours(seconds), share)
            }
        }
        (error ?: owner.error)?.let { Text(it, style = body(Panel.Alert, 13)) }
    }

    if (estimating) {
        Estimate(journal, onClose = { estimating = false }) { valvesH, onH ->
            estimating = false
            scope.launch {
                try {
                    journal = owner.routes.estimate(valvesH, onH)
                } catch (e: IOException) {
                    error = e.message
                }
            }
        }
    }

    if (confirm) {
        AlertDialog(
            onDismissRequest = { confirm = false },
            containerColor = Panel.MetalBottom,
            title = { Text("New valves?", style = body(Panel.Print, 18)) },
            text = { Text("Their hours and cold starts start again from zero. The amp's own total stays.", style = body(Panel.PrintDim)) },
            confirmButton = {
                TextButton(onClick = {
                    confirm = false
                    scope.launch {
                        try {
                            journal = owner.routes.newValves()
                        } catch (e: IOException) {
                            error = e.message
                        }
                    }
                }) { Print("Start again", size = 11.sp, color = Panel.ValveHot) }
            },
            dismissButton = { TextButton(onClick = { confirm = false }) { Print("Keep", size = 11.sp) } },
        )
    }
}

/**
 * The hours before the journal began, as the owner reckons them: the bridge counts from the day its firmware had a
 * journal, and an amp bought years ago has hours it never saw. A rough figure is worth more than none.
 */
@Composable
private fun Estimate(journal: Journal?, onClose: () -> Unit, onKeep: (Long?, Long?) -> Unit) {
    var valves by remember { mutableStateOf(journal?.let { (it.valvesS / 3600).toString() }.orEmpty()) }
    var amp by remember { mutableStateOf(journal?.let { (it.onS / 3600).toString() }.orEmpty()) }
    AlertDialog(
        onDismissRequest = onClose,
        containerColor = Panel.MetalBottom,
        title = { Text("Earlier use", style = body(Panel.Print, 18)) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Text("The amp counts its hours from now on. If it was used before, a rough figure makes the count " +
                    "honest: about 2 hours an evening, 4 evenings a week, is some 400 hours a year.", style = body(Panel.PrintDim, 13))
                HoursField("These valves, hours so far", valves) { valves = it }
                HoursField("The amp, hours so far", amp) { amp = it }
            }
        },
        confirmButton = {
            TextButton(onClick = { onKeep(valves.toLongOrNull(), amp.toLongOrNull()) },
                enabled = valves.toLongOrNull() != null || amp.toLongOrNull() != null) {
                Print("Keep", size = 11.sp, color = Panel.Ink)
            }
        },
        dismissButton = { TextButton(onClick = onClose) { Print("Cancel", size = 11.sp) } },
    )
}

@Composable
private fun HoursField(label: String, value: String, onChange: (String) -> Unit) {
    OutlinedTextField(
        value = value,
        onValueChange = { v -> onChange(v.filter(Char::isDigit).take(6)) },
        label = { Text(label, style = body(Panel.PrintDim, 12)) },
        suffix = { Text("h", style = body(Panel.PrintDim)) },
        singleLine = true,
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
        colors = OutlinedTextFieldDefaults.colors(
            focusedBorderColor = Panel.Ink, unfocusedBorderColor = Panel.GlassEdge, cursorColor = Panel.Ink,
            focusedTextColor = Panel.Ink, unfocusedTextColor = Panel.Print,
        ),
    )
}

/** The reading, coloured by how it sits against the limits, over the last day's curve. */
@Composable
private fun Thermal(temperatureC: Double?, limits: Limits, log: TemperatureLog?) {
    val level = heat(temperatureC, limits)
    Glass(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(18.dp)) {
            Row(verticalAlignment = Alignment.Bottom) {
                Text(temperatureC?.let { String.format(Locale.US, "%.1f", it) } ?: "– –",
                    style = TextStyle(color = heatColour(level), fontSize = 44.sp, fontWeight = FontWeight.Light))
                Text(" °C", Modifier.padding(bottom = 8.dp), style = body(Panel.PrintDim, 16))
                Spacer(Modifier.weight(1f))
                Print(heatWord(level), Modifier.padding(bottom = 10.dp), color = heatColour(level))
            }
            Spacer(Modifier.height(12.dp))
            val readings = log?.c.orEmpty()
            if (readings.size >= 2) {
                Curve(readings, limits, Modifier.fillMaxWidth().height(120.dp))
                Row(Modifier.fillMaxWidth().padding(top = 6.dp)) {
                    Print("${readings.size * (log?.everyS ?: 300) / 3600} h ago", color = Panel.PrintOff)
                    Spacer(Modifier.weight(1f))
                    Print("Now", color = Panel.PrintOff)
                }
            }
        }
    }
}

/**
 * The standby 5 V: the reading, a word for how it holds, and a scale with the span it has kept to since the bridge
 * started (the band), where it is now (the dot) and the level under which it counts as low (the dashes).
 */
@Composable
private fun SupplyGauge(supply: Supply) {
    val now = supply.nowV ?: return
    val level = rail(supply)
    val colour = railColour(level)
    Glass(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(18.dp)) {
            Row(verticalAlignment = Alignment.Bottom) {
                Text(String.format(Locale.US, "%.2f", now),
                    style = TextStyle(color = colour, fontSize = 30.sp, fontWeight = FontWeight.Light))
                Text(" V", Modifier.padding(bottom = 4.dp), style = body(Panel.PrintDim, 14))
                Spacer(Modifier.weight(1f))
                Print(railWord(level), Modifier.padding(bottom = 6.dp), color = colour)
            }
            Spacer(Modifier.height(14.dp))
            val lowest = supply.lowestV ?: now
            val highest = supply.highestV ?: now
            Canvas(Modifier.fillMaxWidth().height(14.dp)) {
                fun x(v: Double) = (size.width * ((v - SCALE_LOW_V) / (SCALE_HIGH_V - SCALE_LOW_V)).coerceIn(0.0, 1.0)).toFloat()
                val mid = size.height / 2
                drawLine(Panel.GlassEdge, Offset(0f, mid), Offset(size.width, mid), 3f, cap = StrokeCap.Round)
                drawLine(Panel.Amber.copy(alpha = 0.6f), Offset(x(SUPPLY_LOW_V), 0f), Offset(x(SUPPLY_LOW_V), size.height), 1.5f,
                    pathEffect = PathEffect.dashPathEffect(floatArrayOf(3f, 4f)))
                drawLine(colour.copy(alpha = 0.45f), Offset(x(lowest), mid), Offset(x(highest), mid), 7f, cap = StrokeCap.Round)
                drawCircle(colour, 5f, Offset(x(now), mid))
            }
            Row(Modifier.fillMaxWidth().padding(top = 8.dp)) {
                Print(String.format(Locale.US, "Lowest %.2f V", lowest), color = Panel.PrintOff)
                Spacer(Modifier.weight(1f))
                Print(String.format(Locale.US, "Highest %.2f V", highest), color = Panel.PrintOff)
            }
            Spacer(Modifier.height(10.dp))
            Text("The 5 V that stays on in standby: it feeds the amp's logic and its bridge. Lowest and highest " +
                "since the bridge last started.", style = body(Panel.PrintDim, 12))
        }
    }
}

/** The day's readings as a glowing orange line over the two limits, dashed. */
@Composable
private fun Curve(readings: List<Double>, limits: Limits, modifier: Modifier) {
    Canvas(modifier) {
        val low = minOf(readings.min(), limits.warnC - 25) - 2
        val high = maxOf(readings.max(), limits.hotC) + 3
        fun y(c: Double) = (size.height * (1 - (c - low) / (high - low))).toFloat()
        val dx = size.width / (readings.size - 1)
        val dash = PathEffect.dashPathEffect(floatArrayOf(6f, 8f))
        drawLine(Panel.Amber.copy(alpha = 0.5f), Offset(0f, y(limits.warnC)), Offset(size.width, y(limits.warnC)), 1.5f, pathEffect = dash)
        drawLine(Panel.Alert.copy(alpha = 0.6f), Offset(0f, y(limits.hotC)), Offset(size.width, y(limits.hotC)), 1.5f, pathEffect = dash)
        val line = Path().apply {
            readings.forEachIndexed { i, c -> if (i == 0) moveTo(0f, y(c)) else lineTo(i * dx, y(c)) }
        }
        val fill = Path().apply {
            addPath(line)
            lineTo(size.width, size.height)
            lineTo(0f, size.height)
            close()
        }
        drawPath(fill, Brush.verticalGradient(listOf(Panel.ValveHot.copy(alpha = 0.28f), Color.Transparent)))
        drawPath(line, Panel.ValveHot.copy(alpha = 0.25f), style = Stroke(7f, cap = StrokeCap.Round))
        drawPath(line, Panel.ValveCore, style = Stroke(2.2f, cap = StrokeCap.Round))
        drawCircle(Panel.ValveCore, 4.5f, Offset(size.width, y(readings.last())))
    }
}

/** The two limits, a degree at a time; the warning always under the alarm, as the bridge insists. */
@Composable
private fun LimitSteppers(limits: Limits, enabled: Boolean, onChange: (Limits) -> Unit) {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        Limit("Warn at", limits.warnC, Panel.Amber, enabled, Modifier.weight(1f)) { by ->
            val warn = limits.warnC + by
            if (warn >= LOWEST_C && warn < limits.hotC) onChange(limits.copy(warnC = warn))
        }
        Limit("Alarm at", limits.hotC, Panel.Alert, enabled, Modifier.weight(1f)) { by ->
            val hot = limits.hotC + by
            if (hot <= HIGHEST_C && hot > limits.warnC) onChange(limits.copy(hotC = hot))
        }
    }
}

@Composable
private fun Limit(label: String, value: Double, colour: Color, enabled: Boolean, modifier: Modifier, onStep: (Int) -> Unit) {
    Glass(modifier) {
        Row(Modifier.padding(horizontal = 6.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
            TextButton(onClick = { onStep(-1) }, enabled = enabled) { Text("−", style = body(Panel.Print, 18)) }
            Column(Modifier.weight(1f), horizontalAlignment = Alignment.CenterHorizontally) {
                Print(label, color = Panel.PrintDim)
                Text(String.format(Locale.US, "%.0f °C", value), style = body(colour, 17))
            }
            TextButton(onClick = { onStep(1) }, enabled = enabled) { Text("+", style = body(Panel.Print, 18)) }
        }
    }
}

/** One input's share of the listening, as a thin bar lit like a VU segment. */
@Composable
private fun ShareBar(name: String, time: String, share: Float) {
    Column(verticalArrangement = Arrangement.spacedBy(5.dp)) {
        Row {
            Text(name, Modifier.weight(1f), style = body(Panel.Print), maxLines = 1)
            Text(time, style = body(Panel.PrintDim, 13))
        }
        Box(Modifier.fillMaxWidth().height(4.dp).clip(RoundedCornerShape(2.dp)).background(Panel.Glass)) {
            Box(Modifier.fillMaxWidth(share.coerceIn(0.02f, 1f)).height(4.dp).clip(RoundedCornerShape(2.dp))
                .background(Brush.horizontalGradient(listOf(Panel.ValveDeep, Panel.ValveHot, Panel.ValveCore))))
        }
    }
}

fun heatColour(level: Heat): Color = when (level) {
    Heat.HOT -> Panel.Alert
    Heat.WARM -> Panel.Amber
    Heat.NORMAL -> Panel.Ink
    Heat.UNKNOWN -> Panel.PrintDim
}

fun railColour(level: Rail): Color = when (level) {
    Rail.LOW -> Panel.Alert
    Rail.DIPPED -> Panel.Amber
    Rail.STEADY -> Panel.Ink
    Rail.UNKNOWN -> Panel.PrintDim
}

fun railWord(level: Rail): String = when (level) {
    Rail.LOW -> "Low"
    Rail.DIPPED -> "Dipped earlier"
    Rail.STEADY -> "Steady"
    Rail.UNKNOWN -> ""
}

fun heatWord(level: Heat): String = when (level) {
    Heat.HOT -> "Too hot"
    Heat.WARM -> "Running warm"
    Heat.NORMAL -> "Comfortable"
    Heat.UNKNOWN -> ""
}

/** A screen's title, as the panel prints its model name. */
@Composable
fun Title(text: String) {
    Text(text.uppercase(), style = TextStyle(color = Panel.Print, fontSize = 19.sp, fontWeight = FontWeight.SemiBold, letterSpacing = 3.sp))
}

@Composable
fun Section(text: String) {
    Spacer(Modifier.height(4.dp))
    Print(text, color = Panel.PrintDim)
}

@Composable
private fun Big(text: String) {
    Text(text, style = TextStyle(color = Panel.Ink, fontSize = 30.sp, fontWeight = FontWeight.Light))
}

fun body(colour: Color, size: Int = 14) = TextStyle(color = colour, fontSize = size.sp, letterSpacing = 0.3.sp)

private const val MAX_SHARES = 6
private const val SCALE_LOW_V = 4.0     // the gauge's ends: chosen to hold the 4.5 V mark and the nominal 5 V
private const val SCALE_HIGH_V = 5.5
private const val LOWEST_C = 30.0
private const val HIGHEST_C = 90.0
