#Requires -Version 5.1
[CmdletBinding(SupportsShouldProcess)]
param()

$ErrorActionPreference = 'Stop'
$bin = Join-Path $env:LOCALAPPDATA 'ApiAgent\claude-bin'
$apiagent = Join-Path $env:APPDATA 'npm\apiagent.py'
if (!(Test-Path -LiteralPath $apiagent -PathType Leaf)) {
    throw "The installed apiagent.py was not found at $apiagent."
}

$files = [ordered]@{
    'claude.ps1' = @'
# ApiAgent Claude command
$apiagent = Join-Path $env:APPDATA 'npm\apiagent.py'
if ($MyInvocation.ExpectingInput) {
    $input | & python $apiagent claude-cli @args
} else {
    & python $apiagent claude-cli @args
}
exit $LASTEXITCODE
'@
    'claude.cmd' = @'
@echo off
rem ApiAgent Claude command
setlocal DisableDelayedExpansion
python "%APPDATA%\npm\apiagent.py" claude-cli %*
exit /b %ERRORLEVEL%
'@
    'claude' = @'
#!/usr/bin/env bash
# ApiAgent Claude command
exec python "$(cygpath -m "$APPDATA")/npm/apiagent.py" claude-cli "$@"
'@
}

foreach ($name in $files.Keys) {
    $path = Join-Path $bin $name
    if ((Test-Path -LiteralPath $path) -and !(Select-String -LiteralPath $path -Pattern 'ApiAgent Claude command' -Quiet)) {
        throw "An existing command is already installed at $path."
    }
}

if ($PSCmdlet.ShouldProcess($bin, 'Install Claude command entry points and prepend the user PATH')) {
    $null = [IO.Directory]::CreateDirectory($bin)
    foreach ($name in $files.Keys) {
        $contents = ($files[$name] + "`n") -replace '\r\n', "`n"
        if ($name -eq 'claude.cmd') { $contents = $contents -replace '\n', "`r`n" }
        [IO.File]::WriteAllText((Join-Path $bin $name), $contents, [Text.UTF8Encoding]::new($false))
    }

    $key = [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey('Environment')
    try {
        $rawPath = [string]$key.GetValue('Path', '', 'DoNotExpandEnvironmentNames')
        $entries = $rawPath -split ';' | Where-Object {
            [Environment]::ExpandEnvironmentVariables($_.Trim('"')).TrimEnd('\') -ine $bin
        }
        $userPath = (@($bin) + @($entries)) -join ';'
        $kind = if ($key.GetValueNames() -contains 'Path') { $key.GetValueKind('Path') } else { 'ExpandString' }
        $key.SetValue('Path', $userPath, $kind)
    } finally {
        $key.Dispose()
    }

    if (-not ('ApiAgent.EnvironmentChange' -as [type])) {
        Add-Type -Namespace ApiAgent -Name EnvironmentChange -MemberDefinition @'
[System.Runtime.InteropServices.DllImport("user32.dll", CharSet = System.Runtime.InteropServices.CharSet.Unicode)]
public static extern System.IntPtr SendMessageTimeout(System.IntPtr window, uint message, System.UIntPtr wParam,
    string lParam, uint flags, uint timeout, out System.UIntPtr result);
'@
    }
    $result = [UIntPtr]::Zero
    $null = [ApiAgent.EnvironmentChange]::SendMessageTimeout([IntPtr]0xffff, 0x1a, [UIntPtr]::Zero,
        'Environment', 2, 1000, [ref]$result)
}
