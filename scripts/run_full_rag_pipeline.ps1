# Run Full RAG Pipeline: Crawl -> Ingest -> Test Chatbot
# Chạy full luồng từ crawl documents đến test chatbot

param(
    [string]$DocumentsDir = "knowledge/financial_docs",
    [string]$TestQuestion = "Làm thế nào để lập ngân sách cá nhân?"
)

Write-Host "`n=== FULL RAG PIPELINE ===" -ForegroundColor Green
Write-Host "Step 1: Crawl Documents" -ForegroundColor Cyan
Write-Host "Step 2: Ingest to Vector Store" -ForegroundColor Cyan
Write-Host "Step 3: Test Chatbot" -ForegroundColor Cyan
Write-Host ""

$ErrorActionPreference = "Stop"

# Step 1: Crawl documents
Write-Host "`n[1/3] Crawling financial documents..." -ForegroundColor Yellow
python scripts/crawl_financial_docs.py --sample-only --output $DocumentsDir

if ($LASTEXITCODE -ne 0) {
    Write-Host "Crawl failed!" -ForegroundColor Red
    exit 1
}

$docCount = (Get-ChildItem $DocumentsDir -Filter *.pdf,*.doc,*.docx,*.xls,*.xlsx -ErrorAction SilentlyContinue | Measure-Object).Count
Write-Host "Downloaded $docCount documents" -ForegroundColor Green

# Step 2: Ingest to vector store
Write-Host "`n[2/3] Ingesting documents to vector store..." -ForegroundColor Yellow

docker exec -it fin-ed-service python scripts/ingest_knowledge_docs.py --input-dir /app/$DocumentsDir --batch-size 5

if ($LASTEXITCODE -ne 0) {
    Write-Host "Ingestion failed!" -ForegroundColor Red
    exit 1
}

Write-Host "Ingestion complete" -ForegroundColor Green

# Step 3: Test chatbot
Write-Host "`n[3/3] Testing chatbot..." -ForegroundColor Yellow
Write-Host "Question: $TestQuestion" -ForegroundColor Cyan
Write-Host ""

$testScript = @"
import asyncio
import sys
sys.path.insert(0, '/app')

from app.core.rag_engine_production import production_rag_engine
from app.schemas.education import EducationQuery

async def test():
    if not production_rag_engine.is_initialized:
        await production_rag_engine.initialize()
    
    query = EducationQuery(question='$TestQuestion')
    response = await production_rag_engine.query(query)
    
    print('=== CHATBOT RESPONSE ===')
    print(response.answer)
    print('')
    print(f'Confidence: {response.confidence_score:.2f}')
    print(f'Citations: {len(response.citations)}')
    if response.citations:
        print('Sources:')
        for i, cit in enumerate(response.citations[:3], 1):
            print(f'  {i}. {cit.title or cit.source}')

asyncio.run(test())
"@

docker exec -it fin-ed-service python -c $testScript

Write-Host "`n=== PIPELINE COMPLETE ===" -ForegroundColor Green


