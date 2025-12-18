# Test RAG Chatbot - Full Pipeline
# Crawl -> Ingest -> Test

param(
    [string]$Question = "Làm thế nào để lập ngân sách cá nhân?"
)

Write-Host "`n=== RAG CHATBOT FULL TEST ===" -ForegroundColor Green

# Step 1: Check/Crawl documents
$docsDir = "knowledge/financial_docs"
$pdfFiles = Get-ChildItem $docsDir -Filter "*.pdf" -ErrorAction SilentlyContinue

if ($pdfFiles.Count -eq 0) {
    Write-Host "`n[1/3] Crawling documents..." -ForegroundColor Yellow
    python scripts/crawl_financial_docs.py --sample-only --output $docsDir
} else {
    Write-Host "`n[1/3] Documents exist: $($pdfFiles.Count) PDFs" -ForegroundColor Green
}

# Step 2: Ingest (in Docker)
Write-Host "`n[2/3] Ingesting documents..." -ForegroundColor Yellow
docker exec fin-ed-service python scripts/ingest_knowledge_docs.py 2>&1

# Step 3: Test chatbot
Write-Host "`n[3/3] Testing chatbot..." -ForegroundColor Yellow
Write-Host "Question: $Question" -ForegroundColor Cyan
Write-Host ""

$testCode = @"
import asyncio
import sys
sys.path.insert(0, '/app')

from app.core.rag_engine_production import production_rag_engine
from app.schemas.education import EducationQuery

async def test():
    if not production_rag_engine.is_initialized:
        print('Initializing RAG engine...')
        await production_rag_engine.initialize()
    
    query = EducationQuery(question='$Question')
    response = await production_rag_engine.query(query)
    
    print('=== RESPONSE ===')
    print(response.answer)
    print('')
    print(f'Confidence: {response.confidence_score:.2f}')
    print(f'Citations: {len(response.citations)}')

asyncio.run(test())
"@

docker exec fin-ed-service python -c $testCode

Write-Host "`n=== DONE ===" -ForegroundColor Green


