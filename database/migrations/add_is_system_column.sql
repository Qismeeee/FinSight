-- Migration: Add is_system column to categories table
-- This column was missing in the deployed database

-- Add is_system column if it doesn't exist
DO $$ 
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'finsight_budget' 
        AND table_name = 'categories' 
        AND column_name = 'is_system'
    ) THEN
        ALTER TABLE finsight_budget.categories 
        ADD COLUMN is_system BOOLEAN DEFAULT false NOT NULL;
        
        -- Create index for is_system if it doesn't exist
        IF NOT EXISTS (
            SELECT 1 FROM pg_indexes 
            WHERE schemaname = 'finsight_budget' 
            AND tablename = 'categories' 
            AND indexname = 'idx_categories_system'
        ) THEN
            CREATE INDEX idx_categories_system ON finsight_budget.categories(is_system, is_active);
        END IF;
        
        RAISE NOTICE 'Column is_system added successfully to finsight_budget.categories';
    ELSE
        RAISE NOTICE 'Column is_system already exists in finsight_budget.categories';
    END IF;
END $$;
