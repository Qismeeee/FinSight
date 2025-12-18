-- Migration: Fix category schema issues
-- Description: Align database schema with SQLAlchemy models and fix foreign key references

-- 1) Drop any stray public.categories (caused by earlier ORM without schema)
DROP TABLE IF EXISTS public.categories CASCADE;

-- 2) Ensure FK to core users is correct
ALTER TABLE IF EXISTS finsight_budget.categories
    DROP CONSTRAINT IF EXISTS categories_user_id_fkey;

ALTER TABLE finsight_budget.categories
    ADD CONSTRAINT categories_user_id_fkey
    FOREIGN KEY (user_id) REFERENCES finsight_core.users(id) ON DELETE CASCADE;

-- 3) Ensure parent FK is schema-qualified
ALTER TABLE IF EXISTS finsight_budget.categories
    DROP CONSTRAINT IF EXISTS categories_parent_category_id_fkey;

ALTER TABLE finsight_budget.categories
    ADD CONSTRAINT categories_parent_category_id_fkey
    FOREIGN KEY (parent_category_id) REFERENCES finsight_budget.categories(id);

-- 4) Rename column if using old name
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema='finsight_budget' 
        AND table_name='categories' 
        AND column_name='is_system_category'
    ) THEN
        ALTER TABLE finsight_budget.categories RENAME COLUMN is_system_category TO is_system;
    END IF;
END $$;

-- 5) Ensure category_type is NOT NULL with proper defaults
UPDATE finsight_budget.categories SET category_type = 'expense' WHERE category_type IS NULL;
ALTER TABLE finsight_budget.categories ALTER COLUMN category_type SET NOT NULL;
ALTER TABLE finsight_budget.categories ALTER COLUMN category_type SET DEFAULT 'expense';

-- 6) Ensure icon and color can be NULL (as per current API)
ALTER TABLE finsight_budget.categories ALTER COLUMN icon DROP NOT NULL;
ALTER TABLE finsight_budget.categories ALTER COLUMN color DROP NOT NULL;

-- 7) Add is_active column if missing
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema='finsight_budget' 
        AND table_name='categories' 
        AND column_name='is_active'
    ) THEN
        ALTER TABLE finsight_budget.categories ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT true;
    END IF;
END $$;

-- 8) Ensure updated_at exists
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema='finsight_budget' 
        AND table_name='categories' 
        AND column_name='updated_at'
    ) THEN
        ALTER TABLE finsight_budget.categories ADD COLUMN updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW();
    END IF;
END $$;

-- 9) Verify final schema
SELECT 
    table_schema, 
    table_name, 
    column_name, 
    data_type, 
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'finsight_budget' 
AND table_name = 'categories'
ORDER BY ordinal_position;
