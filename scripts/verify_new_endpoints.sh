#!/bin/bash
# Verify all new endpoints are accessible

set -e

echo "Verifying new endpoints..."
echo ""

BASE_URL="http://localhost:8000"
BUDGET_URL="http://localhost:8002"

echo "1. Checking orchestrator service health..."
curl -f $BASE_URL/health || echo "❌ Orchestrator not healthy"
echo ""

echo "2. Checking budget service health..."
curl -f $BUDGET_URL/health || echo "❌ Budget not healthy"
echo ""

echo "3. Checking conversation routes (search endpoint)..."
curl -f "$BASE_URL/api/v1/conversations?limit=1" > /dev/null 2>&1 && echo "✅ Conversations endpoint OK" || echo "❌ Conversations endpoint failed"
echo ""

echo "4. Checking recurring analytics routes..."
curl -f "$BUDGET_URL/api/v1/recurring/upcoming-events?days=30" > /dev/null 2>&1 && echo "✅ Upcoming events endpoint OK" || echo "❌ Upcoming events endpoint failed"
echo ""

echo "5. Checking OpenAPI docs..."
echo "   Orchestrator Swagger: $BASE_URL/docs"
echo "   Budget Swagger: $BUDGET_URL/docs"
echo ""

echo "✅ Verification complete. Check endpoints manually with auth token for full test."

