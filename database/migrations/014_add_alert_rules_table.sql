-- Migration: Add alert_rules table for Smart Alerts (budget service)
-- This creates budget.alert_rules and seeds budget_exceeded rules
-- based on existing budget.budgets.alert_threshold values.

BEGIN;

-- Create alert_rules table in budget schema if it doesn't exist
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM information_schema.tables
        WHERE table_schema = 'budget'
          AND table_name = 'alert_rules'
    ) THEN
        CREATE TABLE budget.alert_rules (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id UUID NOT NULL,
            alert_type VARCHAR(64) NOT NULL,
            scope_type VARCHAR(20) NOT NULL CHECK (scope_type IN ('global', 'category', 'account', 'goal', 'budget')),
            scope_ref UUID NULL,
            params JSONB NOT NULL DEFAULT '{}'::jsonb,
            frequency VARCHAR(20) NOT NULL DEFAULT 'immediate' CHECK (frequency IN ('immediate', 'daily_digest', 'weekly_digest')),
            enabled BOOLEAN NOT NULL DEFAULT TRUE,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
        );

        CREATE INDEX idx_alert_rules_user_type
            ON budget.alert_rules (user_id, alert_type);

        CREATE INDEX idx_alert_rules_scope
            ON budget.alert_rules (scope_type, scope_ref);

        RAISE NOTICE 'Created budget.alert_rules table';
    ELSE
        RAISE NOTICE 'budget.alert_rules table already exists, skipping create';
    END IF;
END $$;

-- Seed budget_exceeded rules from existing budgets, for users who don't have rules yet.
DO $$
BEGIN
    INSERT INTO budget.alert_rules (
        id,
        user_id,
        alert_type,
        scope_type,
        scope_ref,
        params,
        frequency,
        enabled,
        created_at,
        updated_at
    )
    SELECT
        gen_random_uuid() AS id,
        b.user_id,
        'budget_exceeded' AS alert_type,
        'budget' AS scope_type,
        b.id AS scope_ref,
        jsonb_build_object(
            'threshold_ratios',
            jsonb_build_array(COALESCE(b.alert_threshold, 0.8)),
            'severity_map',
            jsonb_build_object(
                to_char(COALESCE(b.alert_threshold, 0.8), 'FM0.99'),
                'warning'
            )
        ) AS params,
        'immediate' AS frequency,
        TRUE AS enabled,
        NOW() AS created_at,
        NOW() AS updated_at
    FROM budget.budgets b
    WHERE NOT EXISTS (
        SELECT 1
        FROM budget.alert_rules r
        WHERE r.user_id = b.user_id
          AND r.alert_type = 'budget_exceeded'
          AND r.scope_type = 'budget'
          AND r.scope_ref = b.id
    );

    RAISE NOTICE 'Seeded budget_exceeded rules from existing budgets (where missing)';
END $$;

COMMIT;


