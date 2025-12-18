-- =====================================================
-- AUTH SERVICE SCHEMA
-- Owner: auth-service (port 8001)
-- =====================================================
-- Tables: users, user_sessions, security_logs
-- No cross-schema foreign keys (microservice boundary)
-- =====================================================

-- =====================================================
-- USERS TABLE
-- =====================================================
CREATE TABLE IF NOT EXISTS auth.users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    first_name VARCHAR(100),
    last_name VARCHAR(100),
    phone VARCHAR(20),
    avatar_url VARCHAR(500),
    date_of_birth DATE,
    
    -- Financial profile
    monthly_income NUMERIC(12, 2),
    employment_status VARCHAR(50),
    risk_tolerance VARCHAR(20) DEFAULT 'moderate',
    investment_horizon VARCHAR(20) DEFAULT 'medium',
    
    -- AI preferences
    ai_model_preference VARCHAR(50) DEFAULT 'gpt-3.5-turbo',
    notification_preferences JSONB DEFAULT '{"email": true, "push": true, "sms": false}',
    language_preference VARCHAR(10) DEFAULT 'en',
    timezone VARCHAR(50) DEFAULT 'UTC',
    
    -- Subscription
    subscription_tier VARCHAR(50) DEFAULT 'free',
    subscription_expires_at TIMESTAMP WITH TIME ZONE,
    api_quota_remaining INTEGER DEFAULT 1000,
    
    -- Role for RBAC (admin, user, etc.)
    role VARCHAR(20) NOT NULL DEFAULT 'user',
    
    -- Onboarding status
    onboarding_completed BOOLEAN DEFAULT FALSE,
    onboarding_step VARCHAR(50) DEFAULT 'profile',
    
    -- System fields
    is_active BOOLEAN DEFAULT TRUE,
    is_verified BOOLEAN DEFAULT FALSE,
    email_verified BOOLEAN DEFAULT FALSE,
    phone_verified BOOLEAN DEFAULT FALSE,
    last_login_at TIMESTAMP WITH TIME ZONE,
    failed_login_attempts INTEGER DEFAULT 0,
    locked_until TIMESTAMP WITH TIME ZONE,
    
    -- Preferences (text for flexibility)
    preferences TEXT,
    
    -- Metadata
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    version INTEGER DEFAULT 1
);

-- =====================================================
-- USER SESSIONS TABLE
-- =====================================================
CREATE TABLE IF NOT EXISTS auth.user_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    session_token VARCHAR UNIQUE NOT NULL,
    refresh_token VARCHAR UNIQUE NOT NULL,
    ip_address INET,
    user_agent VARCHAR,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- =====================================================
-- SECURITY LOGS TABLE
-- =====================================================
CREATE TABLE IF NOT EXISTS auth.security_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES auth.users(id) ON DELETE SET NULL,
    event_type VARCHAR NOT NULL,
    event_details TEXT,
    ip_address VARCHAR,
    user_agent VARCHAR,
    success BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- =====================================================
-- INDEXES
-- =====================================================
CREATE INDEX IF NOT EXISTS idx_auth_users_email ON auth.users(email);
CREATE INDEX IF NOT EXISTS idx_auth_users_active ON auth.users(is_active) WHERE is_active = TRUE;
CREATE INDEX IF NOT EXISTS idx_auth_users_subscription ON auth.users(subscription_tier);

CREATE INDEX IF NOT EXISTS idx_auth_sessions_user_id ON auth.user_sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_auth_sessions_token ON auth.user_sessions(session_token);
CREATE INDEX IF NOT EXISTS idx_auth_sessions_active ON auth.user_sessions(is_active) WHERE is_active = TRUE;
CREATE INDEX IF NOT EXISTS idx_auth_sessions_expires ON auth.user_sessions(expires_at);

CREATE INDEX IF NOT EXISTS idx_auth_security_user ON auth.security_logs(user_id);
CREATE INDEX IF NOT EXISTS idx_auth_security_created ON auth.security_logs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_auth_security_event ON auth.security_logs(event_type);

-- =====================================================
-- TRIGGER: Auto-update updated_at
-- =====================================================
CREATE OR REPLACE FUNCTION auth.update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_users_updated_at ON auth.users;
CREATE TRIGGER trg_users_updated_at
    BEFORE UPDATE ON auth.users
    FOR EACH ROW
    EXECUTE FUNCTION auth.update_updated_at();

-- =====================================================
-- COMMENTS
-- =====================================================
COMMENT ON TABLE auth.users IS 'User accounts and profiles - owned by auth service';
COMMENT ON TABLE auth.user_sessions IS 'Active user sessions with JWT tokens';
COMMENT ON TABLE auth.security_logs IS 'Security audit trail for login attempts and sensitive actions';

-- =====================================================
-- COMPLETION LOG
-- =====================================================
DO $$
BEGIN
    RAISE NOTICE 'Auth schema tables created: users, user_sessions, security_logs';
END $$;
