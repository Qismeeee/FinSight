-- Migration: Fix income sign convention
-- Description: Convert negative income amounts to positive
-- Date: 2025-12-13
-- Safe to run multiple times (idempotent)

BEGIN;

-- Record pre-migration state
CREATE TEMP TABLE migration_audit AS
SELECT
    'before' as phase,
    transaction_type,
    COUNT(*) as count,
    SUM(CASE WHEN amount < 0 THEN 1 ELSE 0 END) as negative_count,
    SUM(CASE WHEN amount > 0 THEN 1 ELSE 0 END) as positive_count
FROM budget.transactions
GROUP BY transaction_type;

-- Fix income transactions with negative amounts
UPDATE budget.transactions
SET amount = ABS(amount)
WHERE transaction_type = 'income' AND amount < 0;

-- Record post-migration state
INSERT INTO migration_audit
SELECT
    'after' as phase,
    transaction_type,
    COUNT(*) as count,
    SUM(CASE WHEN amount < 0 THEN 1 ELSE 0 END) as negative_count,
    SUM(CASE WHEN amount > 0 THEN 1 ELSE 0 END) as positive_count
FROM budget.transactions
GROUP BY transaction_type;

-- Show audit results
SELECT * FROM migration_audit ORDER BY phase, transaction_type;

-- Verify no negative income amounts remain
DO $$
DECLARE
    neg_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO neg_count
    FROM budget.transactions
    WHERE transaction_type = 'income' AND amount < 0;

    IF neg_count > 0 THEN
        RAISE EXCEPTION 'Migration failed: % negative income transactions remain', neg_count;
    END IF;
END $$;

COMMIT;

-- Optional: Add CHECK constraint to prevent future issues
-- Uncomment the following lines if you want to enforce positive amounts at database level
-- ALTER TABLE budget.transactions
-- ADD CONSTRAINT check_amount_positive CHECK (amount > 0);
