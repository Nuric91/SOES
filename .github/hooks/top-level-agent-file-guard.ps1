$ErrorActionPreference = 'Stop'

function Write-Decision {
    param(
        [Parameter(Mandatory = $true)][ValidateSet('allow', 'ask', 'deny')][string]$Decision,
        [Parameter(Mandatory = $true)][string]$Reason
    )

    @{
        hookSpecificOutput = @{
            hookEventName = 'PreToolUse'
            permissionDecision = $Decision
            permissionDecisionReason = $Reason
        }
    } | ConvertTo-Json -Depth 6 -Compress
}

function Get-PropertyValue {
    param(
        [Parameter(Mandatory = $false)]$Object,
        [Parameter(Mandatory = $true)][string[]]$Names
    )

    if ($null -eq $Object) {
        return $null
    }

    foreach ($name in $Names) {
        if ($Object.PSObject.Properties.Name -contains $name) {
            return $Object.$name
        }
    }

    return $null
}

function Normalize-AllowedPrefix {
    param([Parameter(Mandatory = $true)][string]$Path)

    $normalized = $Path.Trim().Trim('"').Trim("'").Replace('/', '\')
    $normalized = $normalized -replace '\\\*\*$', ''
    $normalized = $normalized -replace '\*\*$', ''
    $normalized = $normalized -replace '\\\*$', ''
    $normalized = $normalized -replace '\*$', ''

    while ($normalized.StartsWith('.\')) {
        $normalized = $normalized.Substring(2)
    }

    return $normalized.TrimEnd('\')
}

function Convert-ToWorkspaceRelativePath {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][string]$WorkspaceRoot
    )

    $candidate = $Path.Trim().Trim('"').Trim("'")

    if ([string]::IsNullOrWhiteSpace($candidate)) {
        return $null
    }

    if ($candidate -match '[\r\n]') {
        return $null
    }

    $candidate = $candidate.Replace('/', '\')

    if ([System.IO.Path]::IsPathRooted($candidate)) {
        $fullPath = [System.IO.Path]::GetFullPath($candidate)
    }
    else {
        $fullPath = [System.IO.Path]::GetFullPath((Join-Path $WorkspaceRoot $candidate))
    }

    $root = [System.IO.Path]::GetFullPath($WorkspaceRoot.TrimEnd('\') + '\')

    if (-not $fullPath.StartsWith($root, [System.StringComparison]::OrdinalIgnoreCase)) {
        return @{
            Path = $candidate
            RelativePath = $null
            OutsideWorkspace = $true
        }
    }

    return @{
        Path = $candidate
        RelativePath = $fullPath.Substring($root.Length).TrimStart('\')
        OutsideWorkspace = $false
    }
}

function Add-PotentialPath {
    param(
        [Parameter(Mandatory = $true)][AllowEmptyCollection()][System.Collections.Generic.List[string]]$Paths,
        [Parameter(Mandatory = $false)][string]$Key,
        [Parameter(Mandatory = $false)]$Value
    )

    if ($null -eq $Value -or -not ($Value -is [string])) {
        return
    }

    $isPathKey = $Key -match '(?i)(path|file|filename|target|destination|source)'
    $looksPathLike = $Value -match '^(?i)(\.{1,2}[\\/]|[A-Z]:\\|doc[\\/]|\.memory_epicOwner[\\/]|\.memory_ProductOwner[\\/]|\.memory_MilestonePlanner[\\/])'

    if ($isPathKey -or $looksPathLike) {
        $Paths.Add($Value)
    }
}

function Collect-PotentialPaths {
    param(
        [Parameter(Mandatory = $false)]$Node,
        [Parameter(Mandatory = $false)][string]$Key,
        [Parameter(Mandatory = $true)][AllowEmptyCollection()][System.Collections.Generic.List[string]]$Paths
    )

    if ($null -eq $Node) {
        return
    }

    if ($Node -is [string]) {
        Add-PotentialPath -Paths $Paths -Key $Key -Value $Node
        return
    }

    if ($Node -is [System.Collections.IDictionary]) {
        foreach ($entry in $Node.GetEnumerator()) {
            Collect-PotentialPaths -Node $entry.Value -Key ([string]$entry.Key) -Paths $Paths
        }
        return
    }

    if ($Node -is [System.Collections.IEnumerable] -and -not ($Node -is [string])) {
        foreach ($item in $Node) {
            Collect-PotentialPaths -Node $item -Key $Key -Paths $Paths
        }
        return
    }

    foreach ($property in $Node.PSObject.Properties) {
        Collect-PotentialPaths -Node $property.Value -Key $property.Name -Paths $Paths
    }
}

$rawInput = ''

if ([Console]::IsInputRedirected) {
    $rawInput = [Console]::In.ReadToEnd()
}
else {
    $rawInput = ($input | Out-String)
}

if ([string]::IsNullOrWhiteSpace($rawInput)) {
    Write-Decision -Decision 'allow' -Reason 'No hook payload was provided.'
    exit 0
}

try {
    $payload = $rawInput | ConvertFrom-Json -ErrorAction Stop
}
catch {
    Write-Decision -Decision 'deny' -Reason "File guard could not parse PreToolUse payload JSON: $($_.Exception.Message)"
    exit 0
}

$toolName = Get-PropertyValue -Object $payload -Names @('toolName', 'tool_name', 'name')

if ([string]::IsNullOrWhiteSpace($toolName)) {
    $tool = Get-PropertyValue -Object $payload -Names @('tool')
    $toolName = Get-PropertyValue -Object $tool -Names @('name', 'toolName', 'tool_name')
}

$writeToolPattern = '(?i)(edit|write|create|delete|move|rename|patch|notebookedit)'

if (-not [string]::IsNullOrWhiteSpace($toolName) -and $toolName -notmatch $writeToolPattern) {
    Write-Decision -Decision 'allow' -Reason "Tool '$toolName' is not a write-capable tool."
    exit 0
}

$allowedPrefixes = New-Object 'System.Collections.Generic.List[string]'

foreach ($entry in (($env:AGENT_ALLOWED_WRITE_PATHS -split ';') | Where-Object { -not [string]::IsNullOrWhiteSpace($_) })) {
    $prefix = Normalize-AllowedPrefix -Path $entry
    if (-not [string]::IsNullOrWhiteSpace($prefix)) {
        $allowedPrefixes.Add($prefix)
    }
}

if ($allowedPrefixes.Count -eq 0) {
    Write-Decision -Decision 'deny' -Reason 'File guard is missing AGENT_ALLOWED_WRITE_PATHS configuration.'
    exit 0
}

$toolInput = Get-PropertyValue -Object $payload -Names @('toolInput', 'tool_input', 'input', 'arguments', 'params')

if ($null -eq $toolInput) {
    $toolInput = $payload
}

$rawPaths = New-Object 'System.Collections.Generic.List[string]'
Collect-PotentialPaths -Node $toolInput -Paths $rawPaths

if ($rawPaths.Count -eq 0) {
    Write-Decision -Decision 'deny' -Reason "Write-capable tool '$toolName' did not expose target paths to the file guard."
    exit 0
}

$workspaceRoot = (Get-Location).Path
$blockedPaths = New-Object 'System.Collections.Generic.List[string]'
$checkedPaths = New-Object 'System.Collections.Generic.List[string]'

foreach ($rawPath in ($rawPaths | Select-Object -Unique)) {
    $converted = Convert-ToWorkspaceRelativePath -Path $rawPath -WorkspaceRoot $workspaceRoot

    if ($null -eq $converted) {
        continue
    }

    if ($converted.OutsideWorkspace) {
        $blockedPaths.Add($converted.Path)
        continue
    }

    $relativePath = $converted.RelativePath
    $checkedPaths.Add($relativePath)
    $allowed = $false

    foreach ($prefix in $allowedPrefixes) {
        if ($relativePath.Equals($prefix, [System.StringComparison]::OrdinalIgnoreCase) -or
            $relativePath.StartsWith($prefix + '\', [System.StringComparison]::OrdinalIgnoreCase)) {
            $allowed = $true
            break
        }
    }

    if (-not $allowed) {
        $blockedPaths.Add($relativePath)
    }
}

if ($blockedPaths.Count -gt 0) {
    $allowedText = ($allowedPrefixes | ForEach-Object { "$_\**" }) -join ', '
    $blockedText = ($blockedPaths | Select-Object -Unique) -join ', '
    Write-Decision -Decision 'deny' -Reason "Blocked write outside allowed paths. Allowed: $allowedText. Blocked: $blockedText."
    exit 0
}

$checkedText = ($checkedPaths | Select-Object -Unique) -join ', '
Write-Decision -Decision 'allow' -Reason "Write target paths are within the allowed roots: $checkedText."
exit 0
