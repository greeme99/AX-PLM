[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string[]]$InputPath,
    [string]$Root = (Get-Location).Path,
    [switch]$Apply,
    [switch]$AllowChanges
)

$ErrorActionPreference = 'Stop'

function Normalize-Text([string]$Text) {
    return (($Text -replace "`r`n", "`n" -replace "`r", "`n").TrimEnd("`n") + "`n")
}

function Resolve-InputFiles([string[]]$Paths) {
    $files = New-Object System.Collections.Generic.List[string]
    foreach ($input in $Paths) {
        if (Test-Path -LiteralPath $input -PathType Container) {
            Get-ChildItem -LiteralPath $input -Filter '*.md' -File | Sort-Object FullName | ForEach-Object { $files.Add($_.FullName) }
        } elseif (Test-Path -LiteralPath $input -PathType Leaf) {
            $files.Add((Get-Item -LiteralPath $input).FullName)
        } else {
            $matches = Get-ChildItem -Path $input -File -ErrorAction Stop
            $matches | Sort-Object FullName | ForEach-Object { $files.Add($_.FullName) }
        }
    }
    return @($files | Sort-Object -Unique)
}

function Assert-SafeRelativePath([string]$RelativePath, [string]$RootPath) {
    $normalized = $RelativePath.Replace('\', '/')
    while ($normalized.StartsWith('./', [StringComparison]::Ordinal)) { $normalized = $normalized.Substring(2) }
    if ([IO.Path]::IsPathRooted($normalized) -or $normalized -match '(^|/)\.\.(/|$)' -or [string]::IsNullOrWhiteSpace($normalized)) {
        throw "Unsafe imported path: $RelativePath"
    }
    $rootFull = [IO.Path]::GetFullPath($RootPath).TrimEnd('\', '/')
    $candidate = [IO.Path]::GetFullPath((Join-Path $rootFull ($normalized.Replace('/', [IO.Path]::DirectorySeparatorChar))))
    $prefix = $rootFull + [IO.Path]::DirectorySeparatorChar
    if (-not $candidate.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Imported path escapes project root: $RelativePath"
    }
    return [pscustomobject]@{ Relative = $normalized; Full = $candidate }
}

function Is-ProtectedPath([string]$RelativePath) {
    return $RelativePath -eq 'CLAUDE.md' -or $RelativePath -eq 'AGENTS.md' -or
        $RelativePath.StartsWith('.claude/', [StringComparison]::OrdinalIgnoreCase) -or
        $RelativePath.StartsWith('agents/', [StringComparison]::OrdinalIgnoreCase)
}

$rootFull = [IO.Path]::GetFullPath($Root)
$files = Resolve-InputFiles $InputPath
if ($files.Count -eq 0) { throw 'No Markdown input files found.' }

$entries = New-Object System.Collections.Generic.List[object]
foreach ($file in $files) {
    $lines = [IO.File]::ReadAllLines($file)
    for ($i = 0; $i -lt $lines.Length; $i++) {
        if ($lines[$i] -notmatch '^### `(.+)`$') { continue }
        $rawPath = $matches[1]
        $path = Assert-SafeRelativePath $rawPath $rootFull
        $open = $i + 1
        while ($open -lt $lines.Length -and [string]::IsNullOrWhiteSpace($lines[$open])) { $open++ }
        if ($open -ge $lines.Length -or $lines[$open] -notmatch '^````[^\r\n]*$') {
            throw "Missing outer four-backtick fence for $rawPath in $file"
        }
        $close = $open + 1
        while ($close -lt $lines.Length -and $lines[$close] -ne '````') { $close++ }
        if ($close -ge $lines.Length) { throw "Unclosed outer fence for $rawPath in $file" }
        $content = if ($close -eq $open + 1) { '' } else { $lines[($open + 1)..($close - 1)] -join "`n" }
        $entries.Add([pscustomobject]@{
            Source = $file
            Relative = $path.Relative
            Full = $path.Full
            Content = Normalize-Text $content
        })
        $i = $close
    }
}

$unique = @{}
$identicalDuplicates = 0
foreach ($entry in $entries) {
    if ($unique.ContainsKey($entry.Relative)) {
        if ($unique[$entry.Relative].Content -ne $entry.Content) {
            throw "Conflicting duplicate path: $($entry.Relative)"
        }
        $identicalDuplicates++
    } else {
        $unique[$entry.Relative] = $entry
    }
}

$actions = New-Object System.Collections.Generic.List[object]
foreach ($entry in ($unique.Values | Sort-Object Relative)) {
    $exists = Test-Path -LiteralPath $entry.Full -PathType Leaf
    if ($exists) {
        $same = Normalize-Text ([IO.File]::ReadAllText($entry.Full)) -eq $entry.Content
        if ($same) {
            $actions.Add([pscustomobject]@{ Action = 'skip-identical'; Path = $entry.Relative })
        } elseif (Is-ProtectedPath $entry.Relative) {
            throw "Protected file differs and cannot be replaced: $($entry.Relative)"
        } elseif (-not $AllowChanges) {
            throw "Existing file differs; rerun with explicit -AllowChanges to replace: $($entry.Relative)"
        } else {
            $actions.Add([pscustomobject]@{ Action = 'update'; Path = $entry.Relative })
        }
    } else {
        $actions.Add([pscustomobject]@{ Action = 'create'; Path = $entry.Relative })
    }
}

if ($Apply) {
    foreach ($entry in ($unique.Values | Sort-Object Relative)) {
        $action = $actions | Where-Object Path -eq $entry.Relative
        if ($action.Action -eq 'skip-identical') { continue }
        $parent = Split-Path -Parent $entry.Full
        [IO.Directory]::CreateDirectory($parent) | Out-Null
        [IO.File]::WriteAllText($entry.Full, $entry.Content, [Text.UTF8Encoding]::new($false))
    }
}

$mode = if ($Apply) { 'applied' } else { 'preview' }
$created = @($actions | Where-Object Action -eq 'create').Count
$updated = @($actions | Where-Object Action -eq 'update').Count
$skipped = @($actions | Where-Object Action -eq 'skip-identical').Count
Write-Output ("mode={0} bundles={1} blocks={2} unique_paths={3} identical_duplicates={4} created={5} updated={6} skipped_identical={7}" -f `
    $mode, $files.Count, $entries.Count, $unique.Count, $identicalDuplicates,
    $created, $updated, $skipped)
($actions | Sort-Object Action, Path | ForEach-Object { "{0}`t{1}" -f $_.Action, $_.Path })
