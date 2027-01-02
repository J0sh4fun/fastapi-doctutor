[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$ReleaseConfig,
    [string]$ReceiptDirectory,
    [switch]$VerifyOnly,
    [switch]$ResumeWindow,
    [switch]$LocalOnly
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$release = Get-Content -Raw -LiteralPath $ReleaseConfig | ConvertFrom-Json
$opensAt = [DateTimeOffset]$release.opens_at
$closesAt = [DateTimeOffset]$release.closes_at
if (!$release.opens_at -or !$release.closes_at -or $closesAt -le $opensAt) {
    throw 'The release must specify an opening and a later closing time.'
}
if (!$LocalOnly -and $release.browser_check -ne 'passed') { throw 'Browser checks must pass before publication.' }
$archive = Join-Path $root $release.package
if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $release.package_sha256) {
    throw 'The archive does not match the release checksum.'
}
if ($VerifyOnly) {
    Write-Output "Verified package for $($opensAt.ToString('o')) to $($closesAt.ToString('o'))."
    return
}
if (!$ReceiptDirectory) { throw 'Provide a new receipt directory for this run.' }
$now = [DateTimeOffset]::Now
if ($ResumeWindow) {
    if ($now -lt $opensAt -or $now -ge $closesAt) { throw 'Resume only within the approved window.' }
} elseif ($now -ge $opensAt) {
    throw 'Start preflight before the scheduled opening.'
}
$receipt = (New-Item -ItemType Directory -Path $ReceiptDirectory).FullName
$stop = Join-Path $receipt 'window.stop'
$candidate = Join-Path $receipt 'candidate'
$python = (Resolve-Path -LiteralPath (Join-Path $root 'data/zerogpu-smoke-venv/Scripts/python.exe')).Path
$probe = Join-Path $root 'data/cpu-gpu-funnel-probe.py'
$localUrl = 'http://127.0.0.1:7860'

function Write-ProgressLine($Message) {
    Write-Output "[$([DateTimeOffset]::Now.ToString('HH:mm:ss zzz'))] $Message"
}

function Save-Receipt($Name, $Value) {
    $path = Join-Path $receipt "$Name.json"
    $temporary = "$path.tmp"
    [IO.File]::WriteAllText($temporary, (ConvertTo-Json -InputObject $Value -Depth 20))
    Move-Item -LiteralPath $temporary -Destination $path
}

function Start-Child($Role, $Program, $Arguments) {
    Start-Process -FilePath $Program -ArgumentList $Arguments -WindowStyle Hidden -PassThru `
        -WorkingDirectory $candidate `
        -RedirectStandardOutput (Join-Path $receipt "$Role.out.log") `
        -RedirectStandardError (Join-Path $receipt "$Role.err.log")
}

function Wait-Local($Child, $Url) {
    $deadline = [DateTimeOffset]::Now.AddSeconds(45)
    while (!$Child.HasExited -and [DateTimeOffset]::Now -lt $deadline) {
        try { return Invoke-RestMethod -UseBasicParsing -Uri $Url -TimeoutSec 2 }
        catch { Start-Sleep -Milliseconds 400 }
    }
    throw "Server failed to start at $Url"
}

function Get-FunnelStatus {
    $result = & tailscale funnel status --json
    if ($LASTEXITCODE) { throw 'Unable to read Tailscale Funnel status.' }
    return ($result | Out-String | ConvertFrom-Json)
}

function Test-FunnelClosed($State) {
    return $null -eq $State -or @($State.PSObject.Properties).Count -eq 0
}

function Get-FunnelEndpoint($State) {
    foreach ($config in @($State) + @($State.Foreground.PSObject.Properties.Value)) {
        foreach ($entry in $config.AllowFunnel.PSObject.Properties) {
            if ($entry.Value -eq $true -and $entry.Name -match '^[a-zA-Z0-9.-]+\.ts\.net:8443$') {
                $web = $config.Web.PSObject.Properties[$entry.Name].Value
                if ($web.Handlers.'/'.Proxy -eq $localUrl) { return "https://$($entry.Name)" }
            }
        }
    }
}

function Confirm-Local {
    @'
from gradio_client import Client

client = Client("http://127.0.0.1:7860", verbose=False, analytics_enabled=False)
try:
    question = "D\u00f9ng TestClient th\u1ebf n\u00e0o?"
    excerpt = client.predict(question, "testing", api_name="/lookup")
    assert "Using `TestClient`" in excerpt and "```console" in excerpt
    assert "/// info" not in excerpt and "{.internal-link" not in excerpt
    assert "/blob/0.128.0/" in excerpt
    result = client.submit(question, "testing", api_name="/ask").result(timeout=100)
    assert "/blob/0.128.0/" in result[2]
finally:
    client.close()
'@ | & $python -X utf8 -
    if ($LASTEXITCODE) { throw 'Local Gradio preflight failed.' }
}

function Test-WindowOpen {
    return [DateTimeOffset]::Now -lt $closesAt -and !(Test-Path -LiteralPath $stop)
}

function Confirm-Public($Mode, $Endpoint, $Relay) {
    $output = Join-Path $receipt "$Mode.json"
    $arguments = '-X utf8 "{0}" {1} --url {2} --output "{3}"' -f $probe, $Mode, $Endpoint, $output
    if ($Relay) { $arguments += " --relay $Relay" }
    $child = Start-Child "probe-$Mode" $python $arguments
    try {
        # Retain the process handle so Windows PowerShell 5.1 can read ExitCode.
        $null = $child.Handle
        while (!$child.HasExited -and ($Mode -eq 'closed' -or (Test-WindowOpen))) {
            Start-Sleep -Milliseconds 250
        }
        if ($child.HasExited) {
            $child.WaitForExit()
            if ($child.ExitCode -eq 0 -and (Test-Path -LiteralPath $output)) {
                return (Get-Content -Raw -LiteralPath $output | ConvertFrom-Json)
            }
        }
    } finally {
        if (!$child.HasExited) { Stop-Process -Id $child.Id -ErrorAction SilentlyContinue }
    }
}

$services = @()
$tunnel = $endpoint = $relay = $null
try {
    Write-ProgressLine 'Starting package extraction and loopback preflight.'
    if (!$LocalOnly) {
        if (!(Test-Path -LiteralPath $probe)) { throw 'The independent HTTPS probe is missing.' }
        if (!(Test-FunnelClosed (Get-FunnelStatus))) { throw 'Expected Funnel to be closed before this window.' }
    }
    & $python -m zipfile -e $archive $candidate
    if ($LASTEXITCODE) { throw 'Candidate extraction failed.' }
    $env:PYTHONPATH = "$(Join-Path $candidate 'src');$candidate"
    $env:PYTHONUNBUFFERED = '1'
    $env:GRADIO_SERVER_PORT = '7860'
    $env:GRADIO_ANALYTICS_ENABLED = 'False'
    $env:LANGSMITH_TRACING = 'false'
    Remove-Item Env:DOCTUTOR_ENABLE_EVALUATION -ErrorAction SilentlyContinue
    Remove-Item Env:DOCTUTOR_UPLOADS -ErrorAction SilentlyContinue
    $env:DOCTUTOR_BACKEND = 'ollama'
    $env:DOCTUTOR_DATA_DIR = Join-Path $candidate 'data/beta-ollama'
    $env:DOCTUTOR_PORTABLE_DIR = Join-Path $candidate 'data/portable'
    $env:DOCTUTOR_OLLAMA_EMBED_URL = 'http://127.0.0.1:11456'
    $env:DOCTUTOR_OLLAMA_GENERATE_URL = 'http://127.0.0.1:11457'
    $env:OLLAMA_MODELS = (Resolve-Path -LiteralPath (Join-Path $root 'data/ollama')).Path
    $env:OLLAMA_NO_CLOUD = '1'
    $env:OLLAMA_VULKAN = '0'
    $env:OLLAMA_NUM_PARALLEL = '1'
    $env:OLLAMA_MAX_LOADED_MODELS = '1'
    Remove-Item Env:LLAMA_ARG_FIT_TARGET -ErrorAction SilentlyContinue

    $env:OLLAMA_HOST = '127.0.0.1:11456'
    $env:CUDA_VISIBLE_DEVICES = '-1'
    Remove-Item Env:OLLAMA_LLM_LIBRARY -ErrorAction SilentlyContinue
    $cpu = Start-Child 'embedding' 'ollama' 'serve'
    $services += $cpu

    $env:OLLAMA_HOST = '127.0.0.1:11457'
    $env:CUDA_VISIBLE_DEVICES = '0'
    $env:OLLAMA_LLM_LIBRARY = 'cuda_v12'
    $gpu = Start-Child 'generation' 'ollama' 'serve'
    $services += $gpu
    Wait-Local $cpu "$env:DOCTUTOR_OLLAMA_EMBED_URL/api/version" | Out-Null
    Wait-Local $gpu "$env:DOCTUTOR_OLLAMA_GENERATE_URL/api/version" | Out-Null
    $gradio = Start-Child 'gradio' $python '-X utf8 gradio_app.py'
    $services += $gradio
    $config = Wait-Local $gradio "$localUrl/config"
    if ($config.dependencies.api_name -contains 'evaluate' -or $config.dependencies.api_name -contains 'rank_batch') {
        throw 'Evaluation endpoints must be disabled.'
    }
    Confirm-Local
    Write-ProgressLine 'Loopback preflight passed.'
    if (!(Test-WindowOpen)) { return }
    if (!$ResumeWindow -and [DateTimeOffset]::Now -ge $opensAt) { throw 'Preflight missed the scheduled opening.' }
    if (!$ResumeWindow) {
        Write-ProgressLine "Waiting for opening at $($opensAt.ToString('o')). Press Esc if the console shows Select."
    }
    while ([DateTimeOffset]::Now -lt $opensAt -and (Test-WindowOpen)) {
        if ($services.Where({ $_.HasExited }).Count) { throw 'A service stopped before opening.' }
        Start-Sleep -Milliseconds 250
    }
    if (!(Test-WindowOpen)) { return }
    if (!$LocalOnly) {
        Write-ProgressLine 'Opening Funnel and confirming JSON status and public HTTPS.'
        $tunnel = Start-Child 'funnel' 'tailscale' "funnel --https=8443 $localUrl"
        $deadline = [DateTimeOffset]::Now.AddSeconds(70)
        do {
            if ($tunnel.HasExited) { throw 'Funnel exited before HTTPS confirmation.' }
            $state = Get-FunnelStatus
            $endpoint = Get-FunnelEndpoint $state
            if ($endpoint -and (Test-WindowOpen)) {
                $public = Confirm-Public 'open' $endpoint $null
                if ($public.available) {
                    $relay = $public.public_relay
                    Save-Receipt 'funnel-open' $state
                    break
                }
            }
            Start-Sleep -Milliseconds 500
        } while ((Test-WindowOpen) -and [DateTimeOffset]::Now -lt $deadline)
        if (!$relay -or !(Test-WindowOpen)) { throw 'Public HTTPS confirmation did not complete in time.' }
    }
    Save-Receipt 'ready' @{
        url = $(if ($LocalOnly) { $localUrl } else { $endpoint })
        opened_at = [DateTimeOffset]::Now.ToString('o')
        scheduled_close_at = $closesAt.ToString('o')
        public_relay = $relay
        local_only = [bool]$LocalOnly
        local_preflight = 'passed'
    }
    Write-ProgressLine "Window verified. Closing at $($closesAt.ToString('o'))."
    while (Test-WindowOpen) {
        if ($services.Where({ $_.HasExited }).Count -or ($tunnel -and $tunnel.HasExited)) {
            throw 'A service stopped before the end of the window.'
        }
        Start-Sleep -Milliseconds 250
    }
} finally {
    Write-ProgressLine 'Closing the window.'
    try {
        if ($tunnel) {
            if (!$tunnel.HasExited) { Stop-Process -Id $tunnel.Id -ErrorAction SilentlyContinue }
            for ($attempt = 0; $attempt -lt 10; $attempt++) {
                $state = Get-FunnelStatus
                if (Test-FunnelClosed $state) { break }
                Start-Sleep -Milliseconds 500
            }
            if (!(Test-FunnelClosed $state)) {
                & tailscale funnel --https=8443 $localUrl off | Out-Host
                $state = Get-FunnelStatus
            }
            if (!(Test-FunnelClosed $state)) { throw 'Funnel shutdown could not be confirmed.' }
            Save-Receipt 'funnel-closed' $state
            if ($endpoint) {
                $public = Confirm-Public 'closed' $endpoint $relay
                if (!$public -or $public.available) { throw 'Public shutdown could not be confirmed.' }
            }
        }
    } finally {
        $services | Where-Object { -not $_.HasExited } | Stop-Process -ErrorAction SilentlyContinue
    }
    Save-Receipt 'finished' @{closed_at = [DateTimeOffset]::Now.ToString('o'); local_only = [bool]$LocalOnly}
    Write-ProgressLine 'Window closed.'
}
