-- Migration: Add missing columns to fix database errors
-- Addresses the following issues:
-- - ERROR: column transactions.amount_original does not exist
-- - ERROR: column users.preferences does not exist

-- Transaction table fixes
ALTER TABLE finsight_budget.transactions
ADD COLUMN IF NOT EXISTS amount_original VARCHAR(50),
ADD COLUMN IF NOT EXISTS transaction_source VARCHAR(50) DEFAULT 'manual',
ADD COLUMN IF NOT EXISTS vnpay_transaction_id UUID REFERENCES finsight_budget.vnpay_transactions(id),
ADD COLUMN IF NOT EXISTS receipt_id UUID REFERENCES finsight_budget.receipts(id),
ADD COLUMN IF NOT EXISTS currency VARCHAR(3) DEFAULT 'VND',
ADD COLUMN IF NOT EXISTS is_verified BOOLEAN DEFAULT false,
ADD COLUMN IF NOT EXISTS extra_data JSONB DEFAULT '{}';

-- User table fixes
ALTER TABLE finsight_core.users
ADD COLUMN IF NOT EXISTS preferences TEXT DEFAULT '{}',
ADD COLUMN IF NOT EXISTS avatar_url VARCHAR(500);

-- Fix any existing transactions that might have incorrect enum values
ALTER TABLE finsight_budget.transactions
ADD CONSTRAINT IF NOT EXISTS chk_transaction_source
CHECK (transaction_source IN ('manual', 'vnpay_qr', 'bank_sync', 'receipt_ocr', 'csv_import'));

-- Update existing records with default values if needed
UPDATE finsight_budget.transactions
SET transaction_source = 'manual'
WHERE transaction_source IS NULL;

UPDATE finsight_core.users
SET preferences = '{}'
WHERE preferences IS NULL;

-- Add indexes for performance
CREATE INDEX IF NOT EXISTS idx_transactions_vnpay_id ON finsight_budget.transactions(vnpay_transaction_id);
CREATE INDEX IF NOT EXISTS idx_transactions_receipt_id ON finsight_budget.transactions(receipt_id);

-- Grant permissions
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA finsight_budget TO finsight;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA finsight_core TO finsight;