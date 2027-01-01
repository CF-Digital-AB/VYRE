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
    # Gives back the path of the only file with this name in an artifact, when its checksum is right.
    function Get-Package([string]$Artifact, [string]$Filter) {
        $folder = Join-Path $stage $Artifact
        gh run download $RunId --repo $repo --name $Artifact --dir $folder
        if ($LASTEXITCODE) { throw "Artifact download failed: $Artifact" }
        $files = @(Get-ChildItem -LiteralPath $folder -File -Filter $Filter)
        if ($files.Count -ne 1) { throw "Expected one $Filter in $Artifact" }
        $path = $files[0].FullName
        $digest = (Get-Content -Raw -LiteralPath "$path.sha256").Split(' ')[0]
        if ($digest -ne (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash) { throw "Checksum mismatch: $Artifact" }
        # The checksum comes from the same place as the file. The statement names the commit that it was built from.
        gh attestation verify $path --repo $repo --source-ref refs/heads/main --source-digest $head | Out-Host
        if ($LASTEXITCODE) { throw "GitHub has no statement about this file: $Artifact" }
        $path
    }
    $zip = Get-Package 'VYRE-windows-x64-developer' 'VYRE-*-windows-x64-developer.zip'
    # Linux and macOS packages hold no extension, so they are published as CI built and tested them.
    $ready = @(
        Get-Package 'VYRE-linux-x64' 'VYRE-*-linux-x64.tar.gz'
        Get-Package 'VYRE-linux-arm64' 'VYRE-*-linux-arm64.tar.gz'
        Get-Package 'VYRE-macos-arm64' 'VYRE-*-macos-arm64.zip'
    )
    Expand-Archive -LiteralPath $zip -DestinationPath (Join-Path $stage 'extracted')
    # Packages from an earlier build must not be published with these.
    Get-ChildItem -Path (Join-Path $root 'build/packages') -Filter 'VYRE-*' -File -ErrorAction Ignore | Remove-Item
    python tools/package.py --extension $dist --exe (Join-Path $stage 'extracted/VYRE/VYRE.exe')
    if ($LASTEXITCODE) { throw 'Packaging failed' }
    foreach ($path in $ready) { Copy-Item -LiteralPath $path, "$path.sha256" -Destination (Join-Path $root 'build/packages') -Force }
} finally {
    Pop-Location
}
