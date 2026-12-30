package com.scamstop.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.scamstop.app.R
import com.scamstop.app.core.CheckKind

@Composable
fun CheckScreen(
    state: CheckUiState,
    onKindSelected: (CheckKind) -> Unit,
    onInputChanged: (String) -> Unit,
    onSubmit: () -> Unit,
) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
    ) {
        Text(
            text = stringResource(R.string.check_title),
            style = MaterialTheme.typography.headlineSmall,
            fontWeight = FontWeight.Bold,
        )
        Text(
            text = stringResource(R.string.check_subtitle),
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Spacer(Modifier.height(12.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            FilterChip(
                selected = state.kind == CheckKind.MESSAGE,
                onClick = { onKindSelected(CheckKind.MESSAGE) },
                label = { Text(stringResource(R.string.kind_message)) },
            )
            FilterChip(
                selected = state.kind == CheckKind.LINK,
                onClick = { onKindSelected(CheckKind.LINK) },
                label = { Text(stringResource(R.string.kind_link)) },
            )
            FilterChip(
                selected = state.kind == CheckKind.SCREENSHOT,
                onClick = { onKindSelected(CheckKind.SCREENSHOT) },
                label = { Text(stringResource(R.string.kind_screenshot)) },
            )
        }
        Spacer(Modifier.height(12.dp))
        if (state.kind == CheckKind.SCREENSHOT) {
            Text(
                text = stringResource(R.string.kind_screenshot_soon),
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        } else {
            OutlinedTextField(
                value = state.input,
                onValueChange = onInputChanged,
                modifier = Modifier.fillMaxWidth(),
                label = {
                    Text(
                        stringResource(
                            if (state.kind == CheckKind.LINK) R.string.input_link_hint
                            else R.string.input_message_hint,
                        ),
                    )
                },
                minLines = if (state.kind == CheckKind.MESSAGE) 3 else 1,
                maxLines = 6,
                singleLine = state.kind == CheckKind.LINK,
            )
        }
        state.errorKey?.let { key ->
            Spacer(Modifier.height(8.dp))
            Text(
                text = stringResource(
                    if (key == "input_required") R.string.input_required
                    else R.string.error_check_failed,
                ),
                color = MaterialTheme.colorScheme.error,
            )
        }
        Spacer(Modifier.height(12.dp))
        Button(
            onClick = onSubmit,
            enabled = !state.isChecking && state.kind != CheckKind.SCREENSHOT,
            modifier = Modifier.fillMaxWidth(),
        ) {
            Text(
                stringResource(if (state.isChecking) R.string.checking else R.string.check_button),
            )
        }
        state.result?.let { result ->
            Spacer(Modifier.height(16.dp))
            ResultCard(result)
        }
        Spacer(Modifier.height(16.dp))
        Text(
            text = stringResource(R.string.disclaimer),
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}
