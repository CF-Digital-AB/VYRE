[CmdletBinding()]
param(
    [Parameter(Mandatory)][long]$RunId,
    [Parameter(Mandatory)][string]$Extension
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$repo = 'CF-Digital-AB/VYRE'
$dist = (Resolve-Path -LiteralPath $Extension).Path
Push-Location $root
try {
    $head = git rev-parse HEAD
    if ($LASTEXITCODE -or !$head) { throw 'Expected a Git checkout' }
    $dirty = git status --porcelain
    if ($LASTEXITCODE -or $dirty) { throw 'Use a clean checkout' }
    $run = gh api "repos/$repo/actions/runs/$RunId" | ConvertFrom-Json
    if ($LASTEXITCODE -or $run.conclusion -ne 'success' -or $run.head_sha -ne $head -or
        $run.event -ne 'push' -or $run.head_branch -ne 'main' -or
        $run.path -ne '.github/workflows/build.yml' -or $run.head_repository.full_name -ne $repo) {
        throw 'Expected a successful main push build of this exact commit'
    }
    $stage = Join-Path $root "build/runs/$RunId-$([guid]::NewGuid())"
    New-Item -ItemType Directory -Path $stage -ErrorAction Stop | Out-Null
    gh run download $RunId --repo $repo --name VYRE-windows-x64-developer --dir $stage
    if ($LASTEXITCODE) { throw 'Artifact download failed' }
    $archives = @(Get-ChildItem -LiteralPath $stage -File -Filter 'VYRE-*-windows-x64-developer.zip')
    if ($archives.Count -ne 1) { throw 'Expected one developer ZIP' }
    $zip = $archives[0].FullName
    $digest = (Get-Content -Raw -LiteralPath "$zip.sha256").Split(' ')[0]
    if ($digest -ne (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash) { throw 'Checksum mismatch' }
    Expand-Archive -LiteralPath $zip -DestinationPath (Join-Path $stage 'extracted')
    python tools/package.py --extension $dist --exe (Join-Path $stage 'extracted/VYRE/VYRE.exe')
    if ($LASTEXITCODE) { throw 'Packaging failed' }
} finally {
    Pop-Location
}
