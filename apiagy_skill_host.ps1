#requires -Version 7.0
# Used only by the named skill entry points generated for AnyRouter Desktop.
param([string]$OfficialHome, [string]$Entry, [string]$CliState, [hashtable]$KiwiParameters)
$ErrorActionPreference = 'Stop'
$child = [Diagnostics.ProcessStartInfo]::new((Join-Path $PSHOME 'pwsh.exe'))
$child.UseShellExecute = $false
$child.WorkingDirectory = $PWD.ProviderPath
$vars = $child.Environment
foreach ($name in @($vars.Keys)) {
    if ($name -match '^(AGY_|ANTIGRAVITY_|JETSKI_|CODEIUM_|ELECTRON_|GEMINI_|XDG_|CLOUDSDK_CONFIG$|CODEX_HOME$|CODEX_TUI_STATE_DIR$|SSH_CONNECTION$)') {
        [void]$vars.Remove($name)
    }
}
$vars['USERPROFILE'] = $vars['HOME'] = $OfficialHome
$vars['HOMEDRIVE'] = [IO.Path]::GetPathRoot($OfficialHome).TrimEnd('\')
$vars['HOMEPATH'] = $OfficialHome.Substring($vars['HOMEDRIVE'].Length)
$vars['APPDATA'] = Join-Path $OfficialHome 'AppData\Roaming'
$vars['LOCALAPPDATA'] = Join-Path $OfficialHome 'AppData\Local'
$vars['TMP'] = $vars['TEMP'] = Join-Path $vars['LOCALAPPDATA'] 'Temp'
if ($CliState) { $vars['CODEX_TUI_STATE_DIR'] = [IO.Path]::GetFullPath($CliState) }
$child.ArgumentList.Add('-NoProfile')
if ($null -ne $KiwiParameters) {
    # Keep arrays, empty strings and quoted commands intact across the process boundary.
    foreach ($key in @($KiwiParameters.Keys)) {
        if ($KiwiParameters[$key] -is [switch]) { $KiwiParameters[$key] = [bool]$KiwiParameters[$key] }
    }
    $vars['APIAGY_SKILL_ENTRY'] = $Entry
    $vars['APIAGY_SKILL_PARAMS'] = [Management.Automation.PSSerializer]::Serialize($KiwiParameters, 16)
    $child.ArgumentList.Add('-Command')
    $child.ArgumentList.Add(@'
$ErrorActionPreference = 'Stop'
$parameters = [Management.Automation.PSSerializer]::Deserialize($env:APIAGY_SKILL_PARAMS)
$env:APIAGY_SKILL_PARAMS = $null
& $env:APIAGY_SKILL_ENTRY @parameters
exit $LASTEXITCODE
'@)
} else {
    $child.ArgumentList.Add('-File')
    $child.ArgumentList.Add($Entry)
    foreach ($arg in $args) { $child.ArgumentList.Add([string]$arg) }
}
$process = [Diagnostics.Process]::Start($child)
try {
    $process.WaitForExit()
    exit $process.ExitCode
} finally {
    $process.Dispose()
}
