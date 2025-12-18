# Full RAG Pipeline Test: Crawl -> Ingest -> Test Chatbot
# Chạy full luồng từ crawl đến test chatbot

param(
    [string]$TestQuestion = "Làm thế nào để lập ngân sách cá nhân?"
)

Write-Host "`n=== FULL RAG PIPELINE TEST ===" -ForegroundColor Green
Write-Host ""

$ErrorActionPreference = "Continue"

# Step 1: Crawl documents (skip if already exists)
$docsDir = "knowledge/financial_docs"
$docCount = (Get-ChildItem $docsDir -Include *.pdf,*.doc,*.docx,*.xls,*.xlsx -Recurse -ErrorAction SilentlyContinue | Measure-Object).Count

if ($docCount -eq 0) {
    Write-Host "[1/3] Crawling documents..." -ForegroundColor Yellow
    python scripts/crawl_financial_docs.py --sample-only --output $docsDir
    $docCount = (Get-ChildItem $docsDir -Include *.pdf,*.doc,*.docx,*.xls,*.xlsx -Recurse -ErrorAction SilentlyContinue | Measure-Object).Count
    Write-Host "Downloaded $docCount documents" -ForegroundColor Green
} else {
    Write-Host "[1/3] Documents already exist: $docCount files" -ForegroundColor Green
}

# Step 2: Ingest to vector store
Write-Host "`n[2/3] Ingesting to vector store..." -ForegroundColor Yellow

$containerDocsPath = "/app/$docsDir" -replace '\\', '/'
docker exec fin-ed-service python scripts/ingest_knowledge_docs.py --input-dir $containerDocsPath --batch-size 5 2>&1

if ($LASTEXITCODE -ne 0) {
    Write-Host "Ingestion failed or already done" -ForegroundColor Yellow
}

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
    print('Initializing RAG engine...')
    if not production_rag_engine.is_initialized:
        await production_rag_engine.initialize()
        print('RAG engine initialized')
    else:
        print('RAG engine already initialized')
    
    print('')
    print('Querying...')
    query = EducationQuery(question='$TestQuestion')
    response = await production_rag_engine.query(query)
    
    print('')
    print('=== CHATBOT RESPONSE ===')
    print(response.answer)
    print('')
    print(f'Confidence: {response.confidence_score:.2f}')
    print(f'Citations: {len(response.citations)}')
    if response.citations:
        print('Sources:')
        for i, cit in enumerate(response.citations[:3], 1):
            title = getattr(cit, 'title', None) or getattr(cit, 'source', 'Unknown')
            print(f'  {i}. {title}')

asyncio.run(test())
"@

docker exec fin-ed-service python -c $testScript

Write-Host "`n=== TEST COMPLETE ===" -ForegroundColor Green

