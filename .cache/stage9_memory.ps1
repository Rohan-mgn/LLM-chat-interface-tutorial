$taskRoot = Split-Path $PSScriptRoot -Parent
$reportPath = Join-Path $taskRoot 'Stage 9(Files attachments and RAG)/tests/results/completion-final-v2-memory.json'
$livePath = Join-Path $taskRoot 'Stage 9(Files attachments and RAG)/tests/results/completion-final-v2-live/commands.json'
$memoryRows = @{}
$memoryDeadline = [DateTime]::UtcNow.AddHours(2)
$liveObserved = $false
while ([DateTime]::UtcNow -lt $memoryDeadline) {
    if (Test-Path -LiteralPath $livePath) {
        $liveObserved = $true
        $processRows = Get-CimInstance Win32_Process -Filter "name = 'python.exe' OR name = 'ollama.exe' OR name = 'ollama_llama_server.exe'" -ErrorAction SilentlyContinue
        foreach ($processRow in $processRows) {
            $label = $null
            if ($processRow.Name -eq 'python.exe' -and $processRow.CommandLine -match 'tests[\\/](smoke_table_comparisons|smoke_complete_context|evaluate_drawing_chat|qualify_planner|evaluate_rag)\.py') {
                $label = $Matches[1]
            } elseif ($processRow.Name -like 'ollama*') { $label = $processRow.Name }
            if ($label) {
                $observedProcess = Get-Process -Id $processRow.ProcessId -ErrorAction SilentlyContinue
                if ($observedProcess) {
                    $key = "$label/$($processRow.ProcessId)"
                    if (-not $memoryRows.ContainsKey($key)) { $memoryRows[$key] = @{label=$label; pid=$processRow.ProcessId; maximumWorkingSetBytes=0; lifetimePeakWorkingSetBytes=0; samples=0} }
                    $row = $memoryRows[$key]
                    $row.maximumWorkingSetBytes = [Math]::Max($row.maximumWorkingSetBytes, $observedProcess.WorkingSet64)
                    $row.lifetimePeakWorkingSetBytes = [Math]::Max($row.lifetimePeakWorkingSetBytes, $observedProcess.PeakWorkingSet64)
                    $row.samples += 1
                }
            }
        }
        try { $liveReport = Get-Content -LiteralPath $livePath -Raw | ConvertFrom-Json } catch { $liveReport = $null }
        if ($liveReport.complete) { break }
    }
    Start-Sleep -Seconds 5
}
@{version=1; liveObserved=$liveObserved; processes=@($memoryRows.Values); sampleIntervalSeconds=5;
  scope='Evaluator interpreter and launcher processes separately; Ollama process lifetime peaks may predate this run. No request-level peak or baseline memory comparison is claimed.'} |
    ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $reportPath -Encoding utf8
