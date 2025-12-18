#!/bin/bash
# Run migration 015: Add hard/soft budget limit support

set -e

echo "Running migration 015: Add is_hard_limit to budget.budgets..."

# Get database connection from environment or use defaults
DB_HOST="${DB_HOST:-localhost}"
DB_PORT="${DB_PORT:-5432}"
DB_NAME="${DB_NAME:-finsight}"
DB_USER="${DB_USER:-finsight_user}"
DB_PASSWORD="${DB_PASSWORD:-finsight_password}"

# Run migration
PGPASSWORD="$DB_PASSWORD" psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" -f database/migrations/015_add_budget_hard_soft_limit.sql

echo "✅ Migration 015 completed successfully!"

