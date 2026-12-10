# One command -> N finished videos, rendered side by side. Zero Claude tokens while it runs.
#
#   .\scripts\make_videos.ps1 runs\writer\airplane.json runs\writer\tickle.json
#
# Each writer JSON (written by Claude in chat, ~600 tokens each) holds:
#   {"topic": "...", "model": "claude", "hooks": [3], "lines": [11], "visuals": [11]}
# Flow per video (one render): story (Claude's lines) -> voice (Kokoro) -> visuals -> assemble -> QA, all at final quality
#   -DraftOnly renders 540x960 for a quick look instead.
# AI stills download in the background from the start (free tier: 1 image / 45 s per IP;
# with POLLINATIONS_API_KEY set they all come at once).
# Output: one line per video (verdict + path) and one line of stage seconds. Read only that.
# Publish is never automatic (needs INSTAGRAM_ACCESS_TOKEN and a separate command).
[CmdletBinding(PositionalBinding = $false)]
param(
    [Parameter(Mandatory = $true, Position = 0, ValueFromRemainingArguments = $true)][string[]]$WriterFiles,
    [string]$Series = "explainer",
    [switch]$DraftOnly
)
$root = Split-Path -Parent $PSScriptRoot
New-Item -ItemType Directory -Force (Join-Path $root "runs") | Out-Null
$started = Get-Date
# Fail fast (< 2 s): schema, beat count, duration, language/font, bible rules, before any TTS or images.
python -m studio.story.preflight --series $Series @WriterFiles
if ($LASTEXITCODE -ne 0) { Write-Host "Preflight failed: fix the writer file(s) above. Nothing was generated."; exit 1 }
$writers = @($WriterFiles | ForEach-Object { (Resolve-Path $_).Path })
$prefetchLog = Join-Path $root "runs\prefetch.log"
$prefetchArgs = @("-m", "studio.visuals.prefetch", "--series", $Series) + ($writers | ForEach-Object { '"' + $_ + '"' })
$prefetch = Start-Process -FilePath python -ArgumentList $prefetchArgs -WorkingDirectory $root -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput $prefetchLog -RedirectStandardError (Join-Path $root "runs\prefetch.err")
$jobs = foreach ($writer in $writers) {
    Start-Job -ArgumentList $root, $writer, $Series, $(if ($DraftOnly) { "1" } else { "0" }), $prefetch.Id -ScriptBlock {
        param($root, $writer, $series, $draftOnly, $prefetchId)
        Set-Location $root
        $times = [ordered]@{}
        $t0 = Get-Date
        $topic = (Get-Content $writer -Raw | ConvertFrom-Json).topic
        $log = Join-Path $root ("runs\" + ($topic -replace '[^\w]+', '_') + ".log")
        $env:STUDIO_WRITER_FILE = $writer
        python -m studio --ai on story --series $series --topic $topic *> $log
        Remove-Item Env:STUDIO_WRITER_FILE
        $times["story"] = [int]((Get-Date) - $t0).TotalSeconds
        $job = (Select-String -Path $log -Pattern '^job (\S+) ' | Select-Object -Last 1).Matches[0].Groups[1].Value
        $runLog = Join-Path $root "jobs\$job\run.log"
        $storyOk = (Test-Path (Join-Path $root "jobs\$job\script.json")) -and (Select-String -Path $runLog -Pattern '"stage_done".*"stage": "story"' -Quiet)
        if (-not $storyOk) {  # story failed or a gate refused it: spend nothing more
            return [pscustomobject]@{ Topic = $topic; Job = $job; Verdict = "FAILED(story)"; Log = $log; Times = "" }
        }
        # One render only: final quality straight away, QA judges the final file.
        $quality = if ($draftOnly -eq "1") { "draft" } else { "final" }
        $env:STUDIO_SINGLE_PASS = "1"
        foreach ($stage in "voice", "visuals", "avatar", "assemble", "qa") {
            if ($stage -eq "visuals") {  # the background stills must be in the cache before the visuals stage asks for them
                $w0 = Get-Date
                Wait-Process -Id $prefetchId -ErrorAction SilentlyContinue
                $times["images_wait"] = [int]((Get-Date) - $w0).TotalSeconds
            }
            $t0 = Get-Date
            python -m studio run $job --stage $stage --quality $quality *>> $log
            $times[$stage] = [int]((Get-Date) - $t0).TotalSeconds
        }
        $verdict = (Get-Content (Join-Path $root "jobs\$job\report.json") -Raw | ConvertFrom-Json).verdict
        $line = ($times.GetEnumerator() | Where-Object { $_.Key -ne "avatar" } | ForEach-Object { "$($_.Key) $($_.Value)s" }) -join " | "
        [pscustomobject]@{ Topic = $topic; Job = $job; Verdict = $verdict; Log = $log; Times = $line }
    }
}
$results = $jobs | Wait-Job | Receive-Job
$jobs | Remove-Job
foreach ($r in $results) {
    "{0,-40} {1,-6} {2}" -f $r.Topic, $r.Verdict, (Join-Path $root "jobs\$($r.Job)\final.mp4")
    if ($r.Times) { "    $($r.Times)" }
}
if (Test-Path $prefetchLog) { "    " + ((Get-Content $prefetchLog -Raw) -replace '\s+$', '') }
"Total: {0:n0} s" -f ((Get-Date) - $started).TotalSeconds
