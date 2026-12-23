Add-Type -AssemblyName System.Speech
$c = New-Object System.Speech.Recognition.Choices
$l = @(); Get-Content "$PSScriptRoot\say.txt" | % { $n, $r, $t = $_ -split '\|'; $t.TrimEnd('.') -split '\. ' | % { $l += $_ } }
$l += @("Solid gold, on a Super Nintendo","Two moving trucks, and water made of forty five rings","Rolling stones on a flat road","Sixteen balls in three D","The chip moves them, and paints them by hand","A real flag, not a decoration","Thirteen points, tied by fifty threads","And the ship is sinking to you now","Thanks for listening")
$c.Add([string[]]$l)
foreach ($w in $args) { $r = New-Object System.Speech.Recognition.SpeechRecognitionEngine
$r.LoadGrammar((New-Object System.Speech.Recognition.Grammar((New-Object System.Speech.Recognition.GrammarBuilder($c)))))
$r.SetInputToWaveFile("$PSScriptRoot\..\..\..\build\tech-demo\$w"); $t=@()
while ($true) { try { $x = $r.Recognize([TimeSpan]::FromSeconds(6)) } catch { break }; if ($x -eq $null) { break }; $t += "$($x.Text) ($([Math]::Round($x.Confidence,2)))" }
"$w : " + ($t -join ' / ') }
