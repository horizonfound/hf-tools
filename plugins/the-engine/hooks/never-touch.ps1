# Started by Claude Code before every command the Assistant types into the PowerShell tool on a PC
# (hooks.json). The PC twin of never-touch.sh and never_touch.py: it refuses a command that would stop
# a program found by its name (taskkill, tskill, Stop-Process -Name, Get-Process ... | Stop-Process,
# (Get-Process x).Kill(), wmic ... terminate), and lets everything else through.
#
# It can only ever end two ways: 2 (refused, the reason on stderr) or 0 (go ahead). Any trouble of its
# own (odd input, a fault here) lets the command go ahead, silently. Only what PowerShell would RUN is
# looked at, never the words inside quotes. Written for Windows PowerShell 5.1. Keep this file plain ASCII.
$ErrorActionPreference = 'Stop'
try {
    $raw = [Console]::In.ReadToEnd()
    if (-not $raw) { exit 0 }
    # ours (v22 ci): wmic too (wmic ... delete has none of the other words)
    if ($raw -notmatch '(?i)kill|stop-process|spps|terminate|closemainwindow|wmic') { exit 0 }
    $data = $raw | ConvertFrom-Json
    # ours (v22 ci): only the PowerShell tool's own command, as never_touch.py reads only Bash's
    $tool = $data.tool_name
    if ($null -ne $tool -and -not ($tool -is [string] -and $tool -ceq 'PowerShell')) { exit 0 }
    $cmd = $data.tool_input.command
    if (-not ($cmd -is [string])) { exit 0 }
    if ($cmd.Length -eq 0 -or $cmd.Length -gt 1000000) { exit 0 }

    $flat = @('taskkill', 'tskill', 'pkill', 'killall')
    $stops = @('stop-process', 'spps', 'kill')
    $finds = @('get-process', 'gps', 'ps', 'tasklist', 'pgrep', 'get-ciminstance', 'gcim', 'get-wmiobject', 'gwmi')
    $runs = @('cmd', 'bash', 'sh', 'wsl', 'powershell', 'pwsh', 'invoke-expression', 'iex', 'start-process', 'saps', 'start')

    $errs = $null
    $tokens = [System.Management.Automation.PSParser]::Tokenize($cmd, [ref]$errs)
    if (-not $tokens) { exit 0 }

    # cut into statements: a new one starts at every ; and every new line
    $statements = New-Object System.Collections.ArrayList
    $one = New-Object System.Collections.ArrayList
    foreach ($t in $tokens) {
        $kind = [string]$t.Type
        if ($kind -eq 'StatementSeparator' -or $kind -eq 'NewLine') {
            if ($one.Count -gt 0) { [void]$statements.Add($one); $one = New-Object System.Collections.ArrayList }
        } elseif ($kind -ne 'Comment' -and $kind -ne 'LineContinuation') {
            [void]$one.Add($t)
        }
    }
    if ($one.Count -gt 0) { [void]$statements.Add($one) }

    $why = $null
    $found = @{}        # variables that hold programs found by a search
    foreach ($st in $statements) {
        $names = New-Object System.Collections.ArrayList
        $hasStop = $false; $hasFind = $false; $byName = $false; $usesFound = $false
        $hasRun = $false; $killCall = $false; $isWmic = $false; $wmicEnds = $false
        for ($i = 0; $i -lt $st.Count; $i++) {
            $t = $st[$i]
            $kind = [string]$t.Type
            $text = [string]$t.Content
            if ($kind -eq 'Command') {
                $name = ($text -replace '\\', '/').Split('/')[-1].ToLower()
                if ($name.EndsWith('.exe')) { $name = $name.Substring(0, $name.Length - 4) }
                [void]$names.Add($name)
                if ($flat -contains $name) { $why = "$name stops programs by name, and that can close the photographer's browser or editor"; break }
                if ($stops -contains $name) { $hasStop = $true }
                if ($finds -contains $name) { $hasFind = $true }
                if ($runs -contains $name) { $hasRun = $true }
                if ($name -eq 'wmic') { $isWmic = $true }
            } elseif ($kind -eq 'CommandParameter') {
                $p = $text.ToLower().TrimEnd(':')
                if ($p.Length -ge 2 -and '-name'.StartsWith($p)) { $byName = $true }
                if ($p.Length -ge 3 -and '-processname'.StartsWith($p)) { $byName = $true }
            } elseif ($kind -eq 'Variable') {
                if ($found.ContainsKey($text.ToLower())) { $usesFound = $true }
            } elseif ($kind -eq 'Member') {
                $m = $text.ToLower()
                if ($m -eq 'kill' -or $m -eq 'closemainwindow' -or $m -eq 'terminate') { $killCall = $true }
            } elseif ($kind -eq 'CommandArgument' -or $kind -eq 'String') {
                $low = $text.ToLower()
                if ($isWmic -and ($low -eq 'delete' -or $low -eq 'terminate')) { $wmicEnds = $true }
                if ($hasRun -and $low -match '(^|[^a-z0-9_-])(taskkill|tskill|pkill|killall)(\.exe)?($|[^a-z0-9_-])') {
                    $why = "$($Matches[2]) stops programs by name, and that can close the photographer's browser or editor"; break
                }
                # & "taskkill.exe" ...
                if ($kind -eq 'String' -and $i -gt 0 -and [string]$st[$i - 1].Type -eq 'Operator' -and ($st[$i - 1].Content -eq '&' -or $st[$i - 1].Content -eq '.')) {
                    $name = ($low -replace '\\', '/').Split('/')[-1]
                    if ($name.EndsWith('.exe')) { $name = $name.Substring(0, $name.Length - 4) }
                    if ($flat -contains $name) { $why = "$name stops programs by name, and that can close the photographer's browser or editor"; break }
                }
            }
        }
        if ($why) { break }
        if ($hasStop -and $byName) { $why = "it stops programs by name (Stop-Process -Name), and that can close the photographer's browser or editor"; break }
        if (($hasStop -or $killCall) -and ($hasFind -or $usesFound)) { $why = "it stops whatever a search for programs finds, and that can be someone else's program"; break }
        if ($isWmic -and $wmicEnds) { $why = "it stops programs found by a search (wmic), and that can be someone else's program"; break }
        # $x = Get-Process chrome   ->  $x now holds found programs
        if ($hasFind -and $st.Count -ge 2 -and [string]$st[0].Type -eq 'Variable' -and [string]$st[1].Type -eq 'Operator' -and $st[1].Content -eq '=') {
            $found[([string]$st[0].Content).ToLower()] = $true
        }
    }
    if (-not $why) { exit 0 }
    $line = 'Not run, by the Assistant''s rule "never touch another program": ' + $why + '. ' +
        'Stop only something you started yourself, with the Assistant''s own command for it or its exact ' +
        'process number (Stop-Process -Id 12345). If a program looks stuck, tell the photographer in one ' +
        'plain line and let them quit and reopen it. Do not try another way round.'
    [Console]::Error.WriteLine($line)
    exit 2
} catch {
    exit 0
}
