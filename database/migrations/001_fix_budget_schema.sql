-- Migration: Fix Budget Service Schema Mismatches
-- Date: 2025-11-17
-- Description: Align database schema with API models

BEGIN;

-- 1. Fix Budget table: Rename total_amount to amount, is_active to status, add alert_threshold and category_id
ALTER TABLE finsight_budget.budgets 
  ADD COLUMN IF NOT EXISTS category_id UUID NOT NULL DEFAULT '00000000-0000-0000-0000-000000000000',
  ADD COLUMN IF NOT EXISTS amount NUMERIC(12, 2),
  ADD COLUMN IF NOT EXISTS alert_threshold NUMERIC(3, 2) DEFAULT 0.8,
  ADD COLUMN IF NOT EXISTS status VARCHAR(20) DEFAULT 'active';

-- Copy data from old columns to new columns
UPDATE finsight_budget.budgets 
SET amount = total_amount 
WHERE amount IS NULL;

UPDATE finsight_budget.budgets 
SET status = CASE 
  WHEN is_active = true THEN 'active' 
  ELSE 'inactive' 
END
WHERE status = 'active';

-- Make amount NOT NULL after data migration
ALTER TABLE finsight_budget.budgets 
  ALTER COLUMN amount SET NOT NULL;

-- Drop old columns (optional - comment out if you want to keep for rollback)
-- ALTER TABLE finsight_budget.budgets 
--   DROP COLUMN IF EXISTS total_amount,
--   DROP COLUMN IF EXISTS is_active;

-- 2. Fix Transaction table: Add posted_at and transaction_type
ALTER TABLE finsight_budget.transactions 
  ADD COLUMN IF NOT EXISTS posted_at DATE,
  ADD COLUMN IF NOT EXISTS transaction_type VARCHAR(10) DEFAULT 'debit';

-- Set posted_at to transaction_date for existing records
UPDATE finsight_budget.transactions 
SET posted_at = transaction_date 
WHERE posted_at IS NULL;

-- Set transaction_type based on amount
UPDATE finsight_budget.transactions 
SET transaction_type = CASE 
  WHEN amount < 0 THEN 'debit' 
  ELSE 'credit' 
END
WHERE transaction_type = 'debit';

-- Make posted_at NOT NULL after data migration
ALTER TABLE finsight_budget.transactions 
  ALTER COLUMN posted_at SET NOT NULL;

-- Add index for better performance
CREATE INDEX IF NOT EXISTS idx_budgets_category_id ON finsight_budget.budgets(category_id);
CREATE INDEX IF NOT EXISTS idx_budgets_status ON finsight_budget.budgets(status);
CREATE INDEX IF NOT EXISTS idx_transactions_posted_at ON finsight_budget.transactions(posted_at);
CREATE INDEX IF NOT EXISTS idx_transactions_type ON finsight_budget.transactions(transaction_type);

COMMIT;
