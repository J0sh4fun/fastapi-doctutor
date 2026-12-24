# Run from the repository root with: . .\config.example.ps1
$env:OLLAMA_HOST = 'http://127.0.0.1:11434'
$env:DOCTUTOR_DATA_DIR = (Join-Path (Get-Location) 'data')
$env:LANGSMITH_TRACING = 'false'

# To use the local CPU server from the README, set OLLAMA_HOST to port 11437.
