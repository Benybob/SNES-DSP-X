param(
    [ValidateSet("Install", "Collect")]
    [string]$Action = "Install",
    [string]$Drive = "F:\"
)

$ErrorActionPreference = "Stop"

function U16([byte[]]$Bytes, [int]$Offset) {
    return [int]$Bytes[$Offset] + 256 * [int]$Bytes[$Offset + 1]
}

function Get-Runs([byte[]]$Bytes) {
    $runs = @()
    for ($at = 0; $at + 32 -le [Math]::Min($Bytes.Length, 8192); $at += 2048) {
        $head = [Text.Encoding]::ASCII.GetString($Bytes, $at, 16)
        if ($head -ne "DSPXREC1EDV21   ") { continue }
        $run = U16 $Bytes ($at + 18)
        $stage = U16 $Bytes ($at + 20)
        $used = U16 $Bytes ($at + 22)
        $done = (U16 $Bytes ($at + 24)) -eq 0x600D
        $good = $false
        $screen = ""
        if ($used -le 2016 -and $at + 32 + $used -le $Bytes.Length) {
            $sum = 0
            for ($i = 0; $i -lt $used; $i++) { $sum = ($sum + $Bytes[$at + 32 + $i]) -band 0xFFFF }
            $good = $sum -eq (U16 $Bytes ($at + 26))
            $i = $at + 32
            $end = $i + $used
            while ($i + 4 -le $end) {
                $tag = [Text.Encoding]::ASCII.GetString($Bytes, $i, 2)
                $len = U16 $Bytes ($i + 2)
                if ($i + 4 + $len -gt $end) { $good = $false; break }
                if ($tag -eq "TX") {
                    $text = [Text.Encoding]::ASCII.GetString($Bytes, $i + 4, $len)
                    $lines = @()
                    for ($j = 0; $j -lt $text.Length; $j += 32) {
                        $count = [Math]::Min(32, $text.Length - $j)
                        $lines += $text.Substring($j, $count).TrimEnd()
                    }
                    $screen = $lines -join "`r`n"
                }
                $i += 4 + $len
            }
        }
        $runs += [PSCustomObject]@{ Run = $run; Stage = $stage; Done = $done; Good = $good; Screen = $screen }
    }
    return @($runs | Sort-Object Run)
}

try {
    if ($Drive -match '^[A-Za-z]:$') { $Drive += '\' }
    if (-not (Test-Path -LiteralPath $Drive -PathType Container)) {
        throw "Drive $Drive was not found. Connect the SD card and try again."
    }
    $root = (Resolve-Path -LiteralPath $Drive).Path
    $sped = Join-Path $root "SPED"
    $saveDir = Join-Path $sped "SAVE"

    if ($Action -eq "Install") {
        if (-not (Test-Path -LiteralPath (Join-Path $sped "OS.SMC") -PathType Leaf)) {
            if (Test-Path -LiteralPath (Join-Path $sped "SNESOS.SMC")) {
                throw "This card has a Super EverDrive X menu. Use the SD card for the Super EverDrive v2.1."
            }
            throw "SPED\OS.SMC was not found on $root. Check that this is the Super EverDrive v2.1 SD card."
        }
        $source = Join-Path $PSScriptRoot "card\Games\DSPX-V21\DSPXV21.sfc"
        if (-not (Test-Path -LiteralPath $source -PathType Leaf)) {
            throw "The test ROM is missing. Extract the entire ZIP file first."
        }
        $gameDir = Join-Path $root "Games\DSPX-V21"
        $target = Join-Path $gameDir "DSPXV21.sfc"
        New-Item -ItemType Directory -Force -Path $gameDir | Out-Null
        New-Item -ItemType Directory -Force -Path $saveDir | Out-Null

        $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
        if (Test-Path -LiteralPath $target -PathType Leaf) {
            if ((Get-FileHash -LiteralPath $target).Hash -ne (Get-FileHash -LiteralPath $source).Hash) {
                $backup = Join-Path $PSScriptRoot "backup-$stamp"
                New-Item -ItemType Directory -Force -Path $backup | Out-Null
                Copy-Item -LiteralPath $target -Destination $backup
                Write-Host "Previous test ROM backed up to $backup"
            }
        }
        Copy-Item -LiteralPath $source -Destination $target -Force
        if ((Get-FileHash -LiteralPath $target).Hash -ne (Get-FileHash -LiteralPath $source).Hash) {
            throw "The copied ROM does not match the original."
        }
        Write-Host "Installed $target"
        Write-Host "The existing menu and save files were kept."
        Write-Host "Safely eject the card, then open Games > DSPX-V21 > DSPXV21.sfc and choose Load And Start."
    }
    else {
        if (-not (Test-Path -LiteralPath $saveDir -PathType Container)) {
            throw "SPED\SAVE was not found on $root."
        }
        $found = @()
        foreach ($file in Get-ChildItem -LiteralPath $saveDir -File) {
            if ($file.Extension -ine ".srm") { continue }
            if ($file.Length -lt 32 -or $file.Length -gt 1MB) { continue }
            [byte[]]$bytes = [IO.File]::ReadAllBytes($file.FullName)
            $runs = @(Get-Runs $bytes)
            if ($runs.Count -gt 0) {
                $found += [PSCustomObject]@{ File = $file; Runs = $runs }
            }
        }
        if ($found.Count -eq 0) {
            throw "No test save was found in $saveDir. Return to the EverDrive menu after the test, then load another game so the menu writes the save to the SD card."
        }
        $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
        $dest = Join-Path $PSScriptRoot "results-$stamp"
        New-Item -ItemType Directory -Force -Path $dest | Out-Null
        foreach ($item in $found) {
            Copy-Item -LiteralPath $item.File.FullName -Destination $dest
            $report = @()
            foreach ($r in $item.Runs) {
                if (-not $r.Done) {
                    $report += "Run $($r.Run): stopped during step $($r.Stage)"
                } elseif (-not $r.Good) {
                    $report += "Run $($r.Run): damaged save"
                } else {
                    $report += "Run $($r.Run): finished, checksum good"
                    $report += $r.Screen
                }
                $report += ""
            }
            $reportPath = Join-Path $dest ($item.File.BaseName + ".txt")
            [IO.File]::WriteAllText($reportPath, ($report -join "`r`n"))
            Write-Host ($report -join "`r`n")
        }
        Write-Host "Results copied to $dest"
    }
}
catch {
    Write-Host "Error: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
