param([Parameter(Mandatory = $true)][string]$Dir)
# Renders every <id>.json segment list in $Dir to <id>.wav with offline Windows SAPI 5 voices.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$fmt = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(22050, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
Get-ChildItem -Path $Dir -Filter *.json | ForEach-Object {
    $segs = Get-Content -Raw -Encoding UTF8 $_.FullName | ConvertFrom-Json
    $pb = New-Object System.Speech.Synthesis.PromptBuilder
    foreach ($s in $segs) {
        if ($null -ne $s.pause_ms) { $pb.AppendBreak([TimeSpan]::FromMilliseconds([int]$s.pause_ms)); continue }
        $pb.StartVoice([string]$s.voice)
        if ($s.spell) {
            foreach ($ch in ([string]$s.text).ToCharArray()) {
                $pb.AppendTextWithHint([string]$ch, [System.Speech.Synthesis.SayAs]::SpellOut)
                $pb.AppendBreak([TimeSpan]::FromMilliseconds(250))
            }
        } else { $pb.AppendText([string]$s.text) }
        $pb.EndVoice()
    }
    $wav = [System.IO.Path]::ChangeExtension($_.FullName, ".wav")
    $syn = New-Object System.Speech.Synthesis.SpeechSynthesizer
    $syn.Rate = -1
    $syn.SetOutputToWaveFile($wav, $fmt)
    $syn.Speak($pb)
    $syn.SetOutputToNull()
    $syn.Dispose()
}
