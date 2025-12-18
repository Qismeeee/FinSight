# Run Evaluation in Docker Container
# Chạy evaluation trong fin-ed-service container

param(
    [Parameter(Mandatory=$true)]
    [ValidateSet('rag', 'text2sql', 'ml_categorization', 'all')]
    [string]$Component,
    
    [string]$Dataset = "",
    [string]$OutputDir = "results/evaluation",
    [string]$RunId = ""
)

# Generate run ID if not provided
if ([string]::IsNullOrEmpty($RunId)) {
    $timestamp = Get-Date -Format 'yyyyMMdd_HHmmss'
    $RunId = "eval_${Component}_${timestamp}"
}

Write-Host "=== Running Evaluation in Docker ===" -ForegroundColor Green
Write-Host "Component: $Component" -ForegroundColor Cyan
Write-Host "Run ID: $RunId" -ForegroundColor Cyan
Write-Host ""

# Check if container is running
$containerName = "fin-ed-service"
$containerRunning = docker ps --filter "name=$containerName" --format "{{.Names}}"

if (-not $containerRunning) {
    Write-Host "Error: Container $containerName is not running!" -ForegroundColor Red
    Write-Host "Please start it with: docker-compose up -d fin-ed" -ForegroundColor Yellow
    exit 1
}

Write-Host "Container $containerName is running" -ForegroundColor Green

# Determine dataset path
if ([string]::IsNullOrEmpty($Dataset)) {
    switch ($Component) {
        'rag' { $Dataset = "data/eval/rag_test.jsonl" }
        'text2sql' { $Dataset = "data/eval/text2sql_test.jsonl" }
        'ml_categorization' { $Dataset = "data/eval/ml_test.jsonl" }
    }
}

# Create output directory
New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null

Write-Host "Dataset: $Dataset" -ForegroundColor Cyan
Write-Host "Output: $OutputDir" -ForegroundColor Cyan
Write-Host ""

# Check if dataset exists
if (-not (Test-Path $Dataset)) {
    Write-Host "Error: Dataset not found: $Dataset" -ForegroundColor Red
    Write-Host "Create it with: python scripts/create_eval_datasets.py --type $Component --output $Dataset" -ForegroundColor Yellow
    exit 1
}

Write-Host "Dataset found" -ForegroundColor Green
Write-Host ""

# Run evaluation in container
Write-Host "Running evaluation..." -ForegroundColor Yellow

$scriptPath = "/app/scripts/run_comprehensive_evaluation.py"
$containerDataset = "/app/$Dataset" -replace '\\', '/'
$containerOutput = "/app/$OutputDir" -replace '\\', '/'

$command = "python $scriptPath --component $Component --dataset $containerDataset --output-dir $containerOutput --run-id $RunId"

Write-Host "Command: $command" -ForegroundColor Gray
Write-Host ""

docker exec -it $containerName bash -c $command

$exitCode = $LASTEXITCODE

if ($exitCode -eq 0) {
    Write-Host ""
    Write-Host "Evaluation completed successfully!" -ForegroundColor Green
    Write-Host ""
    Write-Host "Results saved in container at: $containerOutput" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "To copy results to host:" -ForegroundColor Yellow
    $copyCmd = "docker cp ${containerName}:${containerOutput} ${OutputDir}"
    Write-Host "  $copyCmd" -ForegroundColor White
    Write-Host ""
    Write-Host "Or view in container:" -ForegroundColor Yellow
    $viewCmd = "docker exec -it ${containerName} ls -la ${containerOutput}"
    Write-Host "  $viewCmd" -ForegroundColor White
} else {
    Write-Host ""
    Write-Host "Evaluation failed with exit code $exitCode" -ForegroundColor Red
    exit $exitCode
}
