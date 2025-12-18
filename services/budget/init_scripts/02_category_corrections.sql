-- Category Corrections table for ML online learning
-- Stores user corrections to ML-predicted categories for model retraining

CREATE TABLE IF NOT EXISTS category_corrections (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    
    -- Transaction data as JSON for retraining (no FK dependency)
    transaction_data TEXT,
    
    -- Category correction info
    predicted_category_id UUID REFERENCES categories(id),
    correct_category_id UUID NOT NULL REFERENCES categories(id),
    
    -- ML metadata
    confidence_score DECIMAL(3, 2),
    
    -- Processing status for batch retraining
    is_processed BOOLEAN DEFAULT FALSE,
    
    -- Optional fields
    transaction_id UUID,
    correction_reason VARCHAR(50),
    notes TEXT,
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Indexes for efficient querying
CREATE INDEX IF NOT EXISTS idx_category_corrections_user_id ON category_corrections(user_id);
CREATE INDEX IF NOT EXISTS idx_category_corrections_is_processed ON category_corrections(is_processed);
CREATE INDEX IF NOT EXISTS idx_category_corrections_created_at ON category_corrections(created_at);

-- Add missing columns to transactions if needed
DO $$
BEGIN
    -- Add transaction_type column if it doesn't exist
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name = 'transactions' AND column_name = 'transaction_type') THEN
        ALTER TABLE transactions ADD COLUMN transaction_type VARCHAR(20) DEFAULT 'expense';
    END IF;
    
    -- Add category_source column if it doesn't exist
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name = 'transactions' AND column_name = 'category_source') THEN
        ALTER TABLE transactions ADD COLUMN category_source VARCHAR(50) DEFAULT 'manual';
    END IF;
    
    -- Add ml_confidence column if it doesn't exist
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name = 'transactions' AND column_name = 'ml_confidence') THEN
        ALTER TABLE transactions ADD COLUMN ml_confidence DECIMAL(3, 2);
    END IF;
    
    -- Add is_recurring column if it doesn't exist
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name = 'transactions' AND column_name = 'is_recurring') THEN
        ALTER TABLE transactions ADD COLUMN is_recurring BOOLEAN DEFAULT FALSE;
    END IF;
END $$;
