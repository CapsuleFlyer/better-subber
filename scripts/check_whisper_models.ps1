# Lists Whisper models already downloaded on this machine and flags incomplete ones.
# Usage: .\scripts\check_whisper_models.ps1

$locations = @(
    @{ Path = "$env:USERPROFILE\.cache\whisper"; Filter = "*.pt"; Label = "openai-whisper" },
    @{ Path = "$env:USERPROFILE\.cache\huggingface\hub"; Filter = "models--*whisper*"; Label = "faster-whisper (Hugging Face)" },
    @{ Path = "$env:USERPROFILE\whisper.cpp\models"; Filter = "ggml-*.bin"; Label = "whisper.cpp" }
)

$found = $false
foreach ($loc in $locations) {
    if (-not (Test-Path $loc.Path)) { continue }
    Get-ChildItem -Path $loc.Path -Filter $loc.Filter -ErrorAction SilentlyContinue | ForEach-Object {
        $found = $true
        if ($_.PSIsContainer) {
            $bytes = (Get-ChildItem $_.FullName -Recurse -File | Measure-Object Length -Sum).Sum
        } else {
            $bytes = $_.Length
        }
        $gb = [math]::Round($bytes / 1GB, 2)
        # Real models are hundreds of MB or more; tiny folders are failed downloads.
        $note = if ($bytes -lt 50MB) { "  <-- looks incomplete, delete and re-download" } else { "" }
        Write-Host ("[{0}] {1}  {2} GB{3}" -f $loc.Label, $_.Name, $gb, $note)
        Write-Host "    $($_.FullName)" -ForegroundColor DarkGray
    }
}
if (-not $found) { Write-Host "No downloaded Whisper models found." }
