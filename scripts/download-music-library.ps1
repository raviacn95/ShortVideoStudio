# Downloads royalty-free music library (Kevin MacLeod / incompetech.com, CC BY 4.0)
param(
  [string]$OutDir = (Join-Path $PSScriptRoot "..\assets\music\library"),
  [switch]$Force
)

$ErrorActionPreference = "Stop"
$BaseUrl = "https://incompetech.com/music/royalty-free/mp3-royaltyfree"

# Curated for social shorts: upbeat, cinematic, energetic
$Tracks = @(
  @{ id = "inspired"; title = "Inspired"; file = "Inspired.mp3"; mood = "upbeat" },
  @{ id = "upbeat-forever"; title = "Upbeat Forever"; file = "Upbeat Forever.mp3"; mood = "upbeat" },
  @{ id = "hyperfun"; title = "Hyperfun"; file = "Hyperfun.mp3"; mood = "upbeat" },
  @{ id = "unity"; title = "Unity"; file = "Unity.mp3"; mood = "upbeat" },
  @{ id = "groove-grove"; title = "Groove Grove"; file = "Groove Grove.mp3"; mood = "upbeat" },
  @{ id = "voltaic"; title = "Voltaic"; file = "Voltaic.mp3"; mood = "energetic" },
  @{ id = "mega-hyper"; title = "Mega Hyper Ultrastorm"; file = "Mega Hyper Ultrastorm.mp3"; mood = "energetic" },
  @{ id = "laser-groove"; title = "Laser Groove"; file = "Laser Groove.mp3"; mood = "energetic" },
  @{ id = "funk-game-loop"; title = "Funk Game Loop"; file = "Funk Game Loop.mp3"; mood = "funk" },
  @{ id = "got-funk"; title = "Got Funk"; file = "Got Funk.mp3"; mood = "funk" },
  @{ id = "sunflower-dance"; title = "Sunflower Dance Party"; file = "Sunflower Dance Party.mp3"; mood = "upbeat" },
  @{ id = "stomp-dance"; title = "StompDance"; file = "StompDance.mp3"; mood = "dance" },
  @{ id = "home-base-groove"; title = "Home Base Groove"; file = "Home Base Groove.mp3"; mood = "groove" },
  @{ id = "flutey-funk"; title = "Flutey Funk"; file = "Flutey Funk.mp3"; mood = "funk" },
  @{ id = "brain-dance"; title = "Brain Dance"; file = "Brain Dance.mp3"; mood = "dance" },
  @{ id = "monkeys"; title = "Monkeys Spinning Monkeys"; file = "Monkeys Spinning Monkeys.mp3"; mood = "playful" },
  @{ id = "martys-plan"; title = "Marty Gots a Plan"; file = "Marty Gots a Plan.mp3"; mood = "cinematic" },
  @{ id = "impact-moderato"; title = "Impact Moderato"; file = "Impact Moderato.mp3"; mood = "cinematic" },
  @{ id = "wallpaper"; title = "Wallpaper"; file = "Wallpaper.mp3"; mood = "ambient" },
  @{ id = "funky-chunk"; title = "Funky Chunk"; file = "Funky Chunk.mp3"; mood = "funk" }
)

New-Item -ItemType Directory -Path $OutDir -Force | Out-Null

$manifest = @{
  license = "Creative Commons Attribution 4.0 (CC BY 4.0)"
  source = "https://incompetech.com/"
  attribution = "Music by Kevin MacLeod (incompetech.com) - Licensed under CC BY 4.0"
  tracks = @()
}

$ok = 0
foreach ($t in $Tracks) {
  $dest = Join-Path $OutDir $t.file
  if ((Test-Path $dest) -and -not $Force) {
    Write-Host "Skip (exists): $($t.title)"
    $ok++
  } else {
    $encoded = [Uri]::EscapeDataString($t.file) -replace '%2F','/'
    $url = "$BaseUrl/$encoded"
    Write-Host "Downloading: $($t.title)..."
    try {
      Invoke-WebRequest -Uri $url -OutFile $dest -UseBasicParsing -TimeoutSec 120
      $ok++
    } catch {
      Write-Warning "Failed: $($t.title) - $_"
      continue
    }
  }
  $manifest.tracks += @{
    id = $t.id
    title = $t.title
    file = "library/$($t.file)"
    mood = $t.mood
    license = "CC BY 4.0"
    artist = "Kevin MacLeod"
  }
}

$manifestPath = Join-Path (Split-Path $OutDir -Parent) "manifest.json"
$json = $manifest | ConvertTo-Json -Depth 5
[System.IO.File]::WriteAllText($manifestPath, $json, [System.Text.UTF8Encoding]::new($false))
Write-Host "`nDownloaded $ok / $($Tracks.Count) tracks"
Write-Host "Manifest: $manifestPath"
