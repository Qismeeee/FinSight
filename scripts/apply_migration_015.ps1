# PowerShell script to apply migration 015
# Run this from project root

$ErrorActionPreference = "Stop"

Write-Host "Applying migration 015: Add is_hard_limit to budget.budgets..." -ForegroundColor Cyan

# Get database connection from environment or use defaults
$DB_HOST = if ($env:DB_HOST) { $env:DB_HOST } else { "localhost" }
$DB_PORT = if ($env:DB_PORT) { $env:DB_PORT } else { "5432" }
$DB_NAME = if ($env:POSTGRES_DB) { $env:POSTGRES_DB } else { "finsight" }
$DB_USER = if ($env:POSTGRES_USER) { $env:POSTGRES_USER } else { "finsight" }

$migrationFile = "database\migrations\015_add_budget_hard_soft_limit.sql"

if (-not (Test-Path $migrationFile)) {
    Write-Host "Error: Migration file not found: $migrationFile" -ForegroundColor Red
    exit 1
}

# Try Docker first (if postgres container exists)
$dockerContainer = docker ps --filter "name=finsight-postgres" --format "{{.Names}}" 2>$null
if ($dockerContainer) {
    Write-Host "Using Docker container: $dockerContainer" -ForegroundColor Cyan
    Write-Host "Applying migration via Docker..." -ForegroundColor Gray
    
    $dockerResult = docker exec -i finsight-postgres psql -U finsight -d finsight < $migrationFile 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host "`n✅ Migration 015 completed successfully!" -ForegroundColor Green
        exit 0
    } else {
        Write-Host "`n❌ Docker migration failed" -ForegroundColor Red
        Write-Host $dockerResult -ForegroundColor Yellow
    }
}

# Fallback: Check if psql is available locally
$psqlPath = Get-Command psql -ErrorAction SilentlyContinue
if ($psqlPath) {
    Write-Host "Using local psql..." -ForegroundColor Cyan
    Write-Host "Connecting to database: ${DB_NAME}@${DB_HOST}:${DB_PORT}" -ForegroundColor Gray
    
    # Read migration file
    $migrationSQL = Get-Content $migrationFile -Raw
    $env:PGPASSWORD = if ($env:POSTGRES_PASSWORD) { $env:POSTGRES_PASSWORD } else { "CHANGE_ME" }
    
    try {
        $migrationSQL | psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME
        if ($LASTEXITCODE -eq 0) {
            Write-Host "`n✅ Migration 015 completed successfully!" -ForegroundColor Green
        } else {
            Write-Host "`n❌ Migration failed with exit code $LASTEXITCODE" -ForegroundColor Red
            exit 1
        }
    } catch {
        Write-Host "`n❌ Error running migration: $_" -ForegroundColor Red
        exit 1
    } finally {
        $env:PGPASSWORD = $null
    }
} else {
    Write-Host "`n❌ Neither Docker nor psql found." -ForegroundColor Red
    Write-Host "`nOptions:" -ForegroundColor Yellow
    Write-Host "  1. Start Docker: docker-compose up -d postgres" -ForegroundColor Gray
    Write-Host "  2. Install PostgreSQL client tools" -ForegroundColor Gray
    Write-Host "  3. Run manually in database client:" -ForegroundColor Gray
    Write-Host "     docker exec -i finsight-postgres psql -U finsight -d finsight < $migrationFile" -ForegroundColor Gray
    exit 1
}

