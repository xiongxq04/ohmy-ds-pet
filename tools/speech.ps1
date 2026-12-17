# Windows PowerShell 5.1, offline generation for the bundled Chinese speech cues
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.SpeechSynthesis.SpeechSynthesizer,Windows.Media.SpeechSynthesis,ContentType=WindowsRuntime]
$voice = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
$voice.Voice = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | Where-Object DisplayName -Match 'Yaoyao' | Select-Object -First 1
$voice.Options.SpeakingRate = 1.08
$voice.Options.AudioPitch = 1.14
$await = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
} | Select-Object -First 1
$root = Join-Path (Split-Path $PSScriptRoot -Parent) 'voice'
$i=0
foreach ($line in (Get-Content -Encoding utf8 -Raw "$root\lines.json" | ConvertFrom-Json)) {
    $op = $voice.SynthesizeTextToStreamAsync($line)
    $task = $await.MakeGenericMethod([Windows.Media.SpeechSynthesis.SpeechSynthesisStream]).Invoke($null,@($op))
    $stream = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($task.GetAwaiter().GetResult())
    $file = [IO.File]::Create("$root\$i.wav")
    try { $stream.CopyTo($file) } finally { $file.Dispose(); $stream.Dispose() }
    $i++
}
$voice.Dispose()
