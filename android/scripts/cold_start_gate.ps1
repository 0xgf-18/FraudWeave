param(
    [double]$MaxMedianMs = 2000,
    [string]$ResultsDir = (Join-Path $PSScriptRoot "..\benchmark\build\outputs")
)

$ErrorActionPreference = "Stop"
$files = Get-ChildItem -Path $ResultsDir -Recurse -Filter "*.json" -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -like "*benchmarkData*.json" } |
    Sort-Object LastWriteTime -Descending
if (-not $files) {
    Write-Error "No benchmarkData JSON found under $ResultsDir. Run .\gradlew :benchmark:connectedBenchmarkAndroidTest first."
}

function Find-MetricMedian($node) {
    if ($null -eq $node) { return $null }
    if ($node -is [System.Management.Automation.PSCustomObject]) {
        foreach ($prop in $node.PSObject.Properties) {
            if ($prop.Name -eq "timeToInitialDisplayMs" -and $prop.Value -is [System.Management.Automation.PSCustomObject]) {
                $median = $prop.Value.PSObject.Properties["median"]
                if ($median) { return [double]$median.Value }
            }
            $found = Find-MetricMedian $prop.Value
            if ($null -ne $found) { return $found }
        }
    }
    return $null
}

foreach ($file in $files) {
    $data = Get-Content -Raw $file.FullName | ConvertFrom-Json
    $median = Find-MetricMedian $data
    if ($null -ne $median) {
        Write-Output ("COLD_START file={0} timeToInitialDisplayMs.median={1:F1} gate<={2:F1}" -f $file.Name, $median, $MaxMedianMs)
        if ($median -le $MaxMedianMs) { exit 0 }
        Write-Error "Cold start median $median ms exceeds gate $MaxMedianMs ms"
    }
}
Write-Error "benchmarkData JSON found but no timeToInitialDisplayMs median was present."
