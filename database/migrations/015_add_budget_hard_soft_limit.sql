-- Migration: Add hard/soft limit support for budgets
-- This adds is_hard_limit field to budget.budgets table

DO $$
BEGIN
    -- Add is_hard_limit column if it doesn't exist
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'budget' 
        AND table_name = 'budgets' 
        AND column_name = 'is_hard_limit'
    ) THEN
        ALTER TABLE budget.budgets 
        ADD COLUMN is_hard_limit BOOLEAN NOT NULL DEFAULT FALSE;
        
        COMMENT ON COLUMN budget.budgets.is_hard_limit IS 
        'If TRUE, prevents creating transactions that exceed budget. If FALSE, allows overspending but triggers alerts.';
        
        RAISE NOTICE 'Added is_hard_limit column to budget.budgets';
    ELSE
        RAISE NOTICE 'Column is_hard_limit already exists in budget.budgets';
    END IF;
END $$;

