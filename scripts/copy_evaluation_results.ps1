# Copy Evaluation Results from Docker Container
# Copy kết quả evaluation từ container về host

param(
    [string]$OutputDir = "results/evaluation",
    [string]$ContainerName = "fin-ed-service"
)

Write-Host "=== Copying Evaluation Results from Docker ===" -ForegroundColor Green
Write-Host "Container: $ContainerName" -ForegroundColor Cyan
Write-Host "Output: $OutputDir" -ForegroundColor Cyan
Write-Host ""

# Check if container is running
$containerRunning = docker ps --filter "name=$ContainerName" --format "{{.Names}}"

if (-not $containerRunning) {
    Write-Host "Error: Container $ContainerName is not running!" -ForegroundColor Red
    exit 1
}

# Create output directory
New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null

# Container path
$containerPath = "/app/$OutputDir" -replace '\\', '/'

Write-Host "Copying from container:$containerPath to $OutputDir..." -ForegroundColor Yellow

# Copy results
docker cp "${ContainerName}:${containerPath}" $OutputDir

if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "✓ Results copied successfully!" -ForegroundColor Green
    Write-Host ""
    Write-Host "Files in $OutputDir:" -ForegroundColor Cyan
    Get-ChildItem $OutputDir -Recurse | Select-Object FullName | ForEach-Object {
        Write-Host "  $($_.FullName)" -ForegroundColor White
    }
} else {
    Write-Host ""
    Write-Host "✗ Copy failed" -ForegroundColor Red
    exit 1
}

