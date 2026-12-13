# Run with PowerShell on Windows. Only the two *_frames.png strips are generated.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$items = Join-Path $PSScriptRoot '../CatSeedOriginalLifeFruitResourcePack/textures/items'
$beat = @(0, .12, .52, 1, .74, .32, .12, .34, .80, .60, .36, .24, .16, .10, .06, .03, 0, 0, 0, 0)

function Mix-Color([Drawing.Color]$base, [Drawing.Color]$light, [double]$amount) {
    $a = [Math]::Min(1.0, [Math]::Max(0.0, $amount))
    return [Drawing.Color]::FromArgb(
        $base.R + ($light.R - $base.R) * $a,
        $base.G + ($light.G - $base.G) * $a,
        $base.B + ($light.B - $base.B) * $a)
}

# A spark grows from a dot into a four-point star, then fades before it wraps.
function Draw-Spark($sheet, [int]$top, [int]$x, [int]$y, [int]$age, [int]$direction, $color, $core) {
    $age = $age % $beat.Length
    if ($age -ge 15) { return }
    $y += $top + $direction * [Math]::Floor(($age + 2) / 5)
    $size = 7 - [Math]::Abs($age - 7)
    $sheet.SetPixel($x, $y, (Mix-Color $color $core ($size / 4)))
    if ($size -ge 4) {
        $sheet.SetPixel($x, ($y - 1), $color)
        $sheet.SetPixel($x, ($y + 1), $color)
        $sheet.SetPixel(($x - 1), $y, $color)
        $sheet.SetPixel(($x + 1), $y, $color)
    }
    if ($size -eq 7) {
        $sheet.SetPixel($x, ($y - 2), $color)
        $sheet.SetPixel($x, ($y + 2), $color)
    }
}

function Write-FruitStrip($name, $fading) {
    $path = Join-Path $items "CatSeedOriginalLifeFruit_$name"
    $source = [Drawing.Bitmap]::new("$path.png")
    $strip = [Drawing.Bitmap]::new(16, (16 * $beat.Length))
    try {
        if ($source.Width -ne 16 -or $source.Height -ne 16) { throw "Expected 16x16: $path" }
        $warm = [Drawing.Color]::FromArgb(255, 209, 126)
        $violet = [Drawing.Color]::FromArgb(187, 114, 255)
        $ice = [Drawing.Color]::FromArgb(214, 218, 255)
        $gold = $source.GetPixel(2, 2)
        for ($t = 0; $t -lt $beat.Length; $t++) {
            $top = $t * 16
            if ($fading) {
                Draw-Spark $strip $top 2 2 ($t + 6) 1 $violet $ice
                Draw-Spark $strip $top 14 9 ($t + 13) 1 $violet $ice
                Draw-Spark $strip $top 4 11 $t 1 $violet $ice
            } else {
                Draw-Spark $strip $top 2 4 ($t + 4) -1 $gold ([Drawing.Color]::Cornsilk)
                Draw-Spark $strip $top 14 12 ($t + 19) -1 $gold ([Drawing.Color]::Cornsilk)
                Draw-Spark $strip $top 3 14 ($t + 12) -1 $gold ([Drawing.Color]::Cornsilk)
            }

            # The hand-painted heart occupies x=4..12, y=4..12. Exclude the detached stars.
            $expand = [int](!$fading -and $beat[$t] -ge .7)
            for ($y = 4 - $expand; $y -le 12 + $expand; $y++) {
                $sy = if ($y -lt 5) { $y + $expand } elseif ($y -gt 9) { $y - $expand } else { $y }
                for ($x = 4 - $expand; $x -le 12 + $expand; $x++) {
                    $sx = if ($x -lt 6) { $x + $expand } elseif ($x -gt 10) { $x - $expand } else { $x }
                    if ($sy -ge 11 -and ($sx -le 5 -or $sx -ge 11)) { continue }
                    $pixel = $source.GetPixel($sx, $sy)
                    if ($pixel.A -eq 0) { continue }
                    if ($pixel.R -gt 75) {
                        if ($fading) {
                            # A curved lilac reflection drains toward the tip.
                            $distance = $sy + .5 * [Math]::Abs($sx - 8) - ($t - 1)
                            $light = .12 + .78 * [Math]::Max(0.0, 1 - [Math]::Abs($distance) / 3)
                            $pixel = Mix-Color $pixel $violet $light
                            if ([Math]::Abs($distance) -le .5) { $pixel = Mix-Color $pixel $ice .65 }
                        } else {
                            $radius = [Math]::Abs($x - 8) + [Math]::Abs($y - 8)
                            $pixel = Mix-Color $pixel $warm ($beat[$t] * (1 - $radius * .19))
                            if ($sx -eq 6 -and $sy -eq 6) { $pixel = Mix-Color $pixel ([Drawing.Color]::White) .8 }
                        }
                    }
                    $strip.SetPixel($x, ($top + $y), $pixel)
                }
            }
        }
        $strip.Save("$($path)_frames.png", [Drawing.Imaging.ImageFormat]::Png)
    } finally {
        $strip.Dispose()
        $source.Dispose()
    }
}

Write-FruitStrip 'fruit' $false
Write-FruitStrip 'fade_fruit' $true
