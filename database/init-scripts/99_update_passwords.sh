#!/bin/sh
# =============================================================================
# Update Database Role Passwords from Environment Variables
# =============================================================================
# This script is run after database initialization to set proper passwords
# for service-specific database users from environment variables.
#
# USAGE: This script is automatically run by the postgres entrypoint
#        if placed in /docker-entrypoint-initdb.d/
#
# IMPORTANT: Passwords should be set in .env file, not hardcoded here
# NOTE: Uses POSIX sh syntax (not bash) for compatibility with postgres image
# =============================================================================

set -e

echo "Updating database role passwords from environment variables..."

# Function to update role password if environment variable is set
# Args: $1 = role_name, $2 = password value
update_password() {
    role_name="$1"
    password="$2"

    if [ -n "$password" ]; then
        echo "Setting password for role: $role_name"
        psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<EOSQL
ALTER ROLE $role_name WITH PASSWORD '$password';
EOSQL
    else
        echo "WARNING: Password for $role_name not set. Skipping."
    fi
}

# Update passwords for each service role
update_password "auth_user" "$AUTH_DB_PASSWORD"
update_password "budget_user" "$BUDGET_DB_PASSWORD"
update_password "report_user" "$REPORT_DB_PASSWORD"
update_password "fin_ed_user" "$FIN_ED_DB_PASSWORD"
update_password "orchestrator_user" "$ORCHESTRATOR_DB_PASSWORD"

echo "Database role password update completed."
