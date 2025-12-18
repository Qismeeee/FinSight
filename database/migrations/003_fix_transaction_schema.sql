-- Migration: Fix Transaction Schema Mismatches
-- Date: 2024-11-24
-- Description: Add missing columns and tables to finsight_budget schema to match SQLAlchemy models

BEGIN;

-- Create missing referenced tables first

-- Create VNPay Transactions table
CREATE TABLE IF NOT EXISTS finsight_budget.vnpay_transactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,

    -- VNPay transaction details
    vnpay_transaction_id VARCHAR(100) UNIQUE NOT NULL,
    vnpay_order_id VARCHAR(100),

    -- Transaction data (store as JSON for flexibility)
    transaction_data JSONB,

    -- Processing status
    status VARCHAR(20) DEFAULT 'pending',  -- pending, processed, error
    error_message TEXT,

    -- Timestamps
    transaction_date TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    processed_at TIMESTAMP WITH TIME ZONE
);

-- Create Receipts table
CREATE TABLE IF NOT EXISTS finsight_budget.receipts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,

    -- Receipt file information
    file_path VARCHAR(500) NOT NULL,
    file_name VARCHAR(200) NOT NULL,
    file_size INTEGER,
    mime_type VARCHAR(50),

    -- OCR extracted data
    merchant_name VARCHAR(200),
    merchant_address VARCHAR(500),
    merchant_tax_code VARCHAR(50),
    receipt_number VARCHAR(100),

    -- Amount and tax
    total_amount VARCHAR(50),  -- VND amount as string
    tax_amount VARCHAR(50),
    service_charge VARCHAR(50),

    -- Receipt details
    receipt_date TIMESTAMP WITH TIME ZONE,
    receipt_type VARCHAR(50),  -- restaurant, retail, fuel, etc.

    -- Processing status
    ocr_status VARCHAR(20) DEFAULT 'pending',  -- pending, processed, failed
    ocr_confidence INTEGER,  -- 0-100 confidence score
    extracted_data JSONB,  -- Full OCR result as JSON

    -- Status flags
    is_verified BOOLEAN DEFAULT FALSE,
    transaction_id UUID,  -- Link to transaction if matched

    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Add missing columns that SQLAlchemy models expect
ALTER TABLE finsight_budget.transactions
  ADD COLUMN IF NOT EXISTS amount_original VARCHAR(50),
  ADD COLUMN IF NOT EXISTS extra_data JSONB DEFAULT '{}';

-- Rename existing metadata column to extra_data if it exists and extra_data doesn't
-- This handles the case where database has 'metadata' but model expects 'extra_data'
DO $$
BEGIN
    -- Check if metadata column exists and extra_data doesn't
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'finsight_budget'
        AND table_name = 'transactions'
        AND column_name = 'metadata'
    ) AND NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'finsight_budget'
        AND table_name = 'transactions'
        AND column_name = 'extra_data'
    ) THEN
        -- Add extra_data column
        ALTER TABLE finsight_budget.transactions ADD COLUMN extra_data JSONB DEFAULT '{}';
        -- Copy data from metadata to extra_data
        UPDATE finsight_budget.transactions SET extra_data = metadata WHERE metadata IS NOT NULL;
    END IF;
END $$;

-- Add other missing columns that the model expects
ALTER TABLE finsight_budget.transactions
  ADD COLUMN IF NOT EXISTS merchant_id UUID REFERENCES finsight_budget.merchants(id),
  ADD COLUMN IF NOT EXISTS transaction_date DATE,
  ADD COLUMN IF NOT EXISTS external_transaction_id VARCHAR(255),
  ADD COLUMN IF NOT EXISTS plaid_transaction_id VARCHAR(255),
  ADD COLUMN IF NOT EXISTS transaction_source VARCHAR(50) DEFAULT 'manual',
  ADD COLUMN IF NOT EXISTS vnpay_transaction_id UUID REFERENCES finsight_budget.vnpay_transactions(id),
  ADD COLUMN IF NOT EXISTS receipt_id UUID REFERENCES finsight_budget.receipts(id),
  ADD COLUMN IF NOT EXISTS currency VARCHAR(3) DEFAULT 'VND',
  ADD COLUMN IF NOT EXISTS ml_confidence DECIMAL(3,2),
  ADD COLUMN IF NOT EXISTS is_verified BOOLEAN DEFAULT false;

-- Add indexes for performance
CREATE INDEX IF NOT EXISTS idx_transactions_merchant_id ON finsight_budget.transactions(merchant_id);
CREATE INDEX IF NOT EXISTS idx_transactions_transaction_date ON finsight_budget.transactions(transaction_date);
CREATE INDEX IF NOT EXISTS idx_transactions_external_id ON finsight_budget.transactions(external_transaction_id);
CREATE INDEX IF NOT EXISTS idx_transactions_source ON finsight_budget.transactions(transaction_source);

-- Add constraints for transaction_source
ALTER TABLE finsight_budget.transactions
  ADD CONSTRAINT chk_transaction_source
  CHECK (transaction_source IN ('manual', 'vnpay_qr', 'bank_sync', 'receipt_ocr', 'csv_import'));

COMMIT;