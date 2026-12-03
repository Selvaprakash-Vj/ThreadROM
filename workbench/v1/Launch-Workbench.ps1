[CmdletBinding()]
param(
    [ValidateRange(1024,65535)][int]$Port = 8780,
    [switch]$CheckOnly,
    [switch]$NoBrowser,
    [string]$Python = 'D:\ThreadROM\.venv\Scripts\python.exe',
    [string]$Snapshot = ''
)
$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
    throw 'ThreadROM Python interpreter not found. Use -Python with the existing venv interpreter.'
}
$Python = (Resolve-Path -LiteralPath $Python).Path
Push-Location -LiteralPath $PSScriptRoot
try {
    Write-Host 'THREADROM W7.1 | Offline research release candidate' -ForegroundColor Cyan
    $manifest = Get-Content -LiteralPath '.\release_manifest.json' -Raw | ConvertFrom-Json
    if ($manifest.version -ne 'W7.1') { throw 'Release version mismatch.' }
    foreach ($entry in $manifest.files.PSObject.Properties) {
        if ($entry.Name -notmatch '^[A-Za-z0-9_.-]+$') { throw 'Unsafe manifest filename.' }
        $f = Join-Path $PSScriptRoot $entry.Name
        if ((Get-FileHash -LiteralPath $f -Algorithm SHA256).Hash -ne $entry.Value) { throw "Release file digest mismatch: $($entry.Name)" }
    }
    $common = @('--owner-authorizes-exact-evidence')
    if ($Snapshot) { $common += @('--snapshot', $Snapshot) }
    & $Python -I -S -B .\release_check.py @common
    if ($LASTEXITCODE -ne 0) { throw 'Offline release check failed. No server started.' }
    if ($CheckOnly) { return }
    $flags = $common + @('--port', [string]$Port)
    if ($NoBrowser) { $flags += '--no-browser' }
    & $Python -I -S -B .\workbench.py @flags
    if ($LASTEXITCODE -ne 0) { throw 'Workbench stopped with an error. Inspect output; no processes were killed.' }
} finally { Pop-Location }
