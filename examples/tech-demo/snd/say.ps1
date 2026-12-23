$dir = $PSScriptRoot
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.GetInstalledVoices() | % { $_.VoiceInfo.Name + " " + $_.VoiceInfo.Culture }
$f = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(8000, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
Get-Content "$dir\say.txt" | % { $n, $r, $t = $_ -split '\|'; $s.Rate = [int]$r; $s.SetOutputToWaveFile("$dir\$n.wav", $f); $s.Speak($t) }
$s.Dispose()
