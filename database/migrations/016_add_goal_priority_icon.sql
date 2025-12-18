-- Migration: Add priority, icon, and color to goals table
-- Also add milestone tracking support

DO $$
BEGIN
    -- Add priority column (high, medium, low)
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'budget' 
        AND table_name = 'goals' 
        AND column_name = 'priority'
    ) THEN
        ALTER TABLE budget.goals
        ADD COLUMN priority VARCHAR(20) DEFAULT 'medium' CHECK (priority IN ('high', 'medium', 'low'));
        
        COMMENT ON COLUMN budget.goals.priority IS 'Goal priority: high, medium, or low';
    END IF;

    -- Add icon column
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'budget' 
        AND table_name = 'goals' 
        AND column_name = 'icon'
    ) THEN
        ALTER TABLE budget.goals
        ADD COLUMN icon VARCHAR(50);
        
        COMMENT ON COLUMN budget.goals.icon IS 'Icon identifier (e.g., vacation, house, car)';
    END IF;

    -- Add color column
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'budget' 
        AND table_name = 'goals' 
        AND column_name = 'color'
    ) THEN
        ALTER TABLE budget.goals
        ADD COLUMN color VARCHAR(7); -- Hex color code
        
        COMMENT ON COLUMN budget.goals.color IS 'Hex color code for UI display (e.g., #FF5733)';
    END IF;

    -- Create goal_milestones table for milestone tracking
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.tables 
        WHERE table_schema = 'budget' 
        AND table_name = 'goal_milestones'
    ) THEN
        CREATE TABLE budget.goal_milestones (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            goal_id UUID NOT NULL REFERENCES budget.goals(id) ON DELETE CASCADE,
            milestone_date DATE NOT NULL,
            target_amount NUMERIC(12, 2) NOT NULL,
            description TEXT,
            achieved BOOLEAN DEFAULT FALSE,
            achieved_at TIMESTAMP WITH TIME ZONE,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
            CONSTRAINT unique_goal_milestone_date UNIQUE (goal_id, milestone_date)
        );

        CREATE INDEX idx_goal_milestones_goal_id ON budget.goal_milestones(goal_id);
        CREATE INDEX idx_goal_milestones_date ON budget.goal_milestones(milestone_date);
        
        COMMENT ON TABLE budget.goal_milestones IS 'Milestone tracking for savings goals';
    END IF;

    RAISE NOTICE 'Added priority, icon, color to goals and created goal_milestones table';
END $$;

