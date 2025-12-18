#!/usr/bin/env python3
"""
Demo Data Seeding Script for FinSight.

This script seeds the database with demo data for testing.
It creates test users and calls the seed-bulk-demo-data endpoint.

Usage:
    python scripts/seed_demo_data.py

Requirements:
    - Docker containers must be running
    - Database must be initialized with categories
"""

import asyncio
import httpx
import os
import sys
from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4

# Configuration
BUDGET_SERVICE_URL = os.getenv("BUDGET_SERVICE_URL", "http://localhost:8000")
AUTH_SERVICE_URL = os.getenv("AUTH_SERVICE_URL", "http://localhost:8000")
API_BASE = os.getenv("API_BASE_URL", "http://localhost:8000")

# Test users for bulk seeding
TEST_USERS = [
    {
        "id": "00000000-0000-0000-0000-000000000001",
        "email": "demo1@finsight.vn",
        "password": "Demo@123456",
        "first_name": "Văn A",
        "last_name": "Nguyễn",
        "profile": "high_income"
    },
    {
        "id": "00000000-0000-0000-0000-000000000002",
        "email": "demo2@finsight.vn",
        "password": "Demo@123456",
        "first_name": "Thị B",
        "last_name": "Trần",
        "profile": "moderate_income"
    },
    {
        "id": "00000000-0000-0000-0000-000000000003",
        "email": "demo3@finsight.vn",
        "password": "Demo@123456",
        "first_name": "Văn C",
        "last_name": "Lê",
        "profile": "student"
    },
    {
        "id": "00000000-0000-0000-0000-000000000004",
        "email": "demo4@finsight.vn",
        "password": "Demo@123456",
        "first_name": "Thị D",
        "last_name": "Phạm",
        "profile": "family"
    },
    {
        "id": "00000000-0000-0000-0000-000000000005",
        "email": "demo5@finsight.vn",
        "password": "Demo@123456",
        "first_name": "Văn E",
        "last_name": "Hoàng",
        "profile": "saver"
    },
]


async def check_health():
    """Check if services are healthy."""
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            response = await client.get(f"{API_BASE}/health")
            if response.status_code == 200:
                print("✓ Orchestrator service is healthy")
                return True
            else:
                print(f"✗ Health check failed: {response.status_code}")
                return False
        except Exception as e:
            print(f"✗ Cannot connect to services: {e}")
            return False


async def register_test_users():
    """Register test users if they don't exist."""
    async with httpx.AsyncClient(timeout=30.0) as client:
        created = 0
        for user in TEST_USERS:
            try:
                # Use form data as expected by the auth service
                response = await client.post(
                    f"{API_BASE}/api/v1/auth/register",
                    data={
                        "email": user["email"],
                        "password": user["password"],
                        "first_name": user["first_name"],
                        "last_name": user["last_name"],
                        "currency": "VND",
                        "timezone": "Asia/Ho_Chi_Minh",
                        "notifications_enabled": "true",
                    }
                )
                if response.status_code in (200, 201):
                    print(f"  ✓ Created user: {user['email']}")
                    created += 1
                elif response.status_code == 409:
                    print(f"  - User exists: {user['email']}")
                elif response.status_code == 400 or response.status_code == 422:
                    data = response.json()
                    if "already" in str(data).lower() or "exists" in str(data).lower():
                        print(f"  - User exists: {user['email']}")
                    else:
                        print(f"  ✗ Failed to create {user['email']}: {data}")
                else:
                    print(f"  ✗ Failed to create {user['email']}: {response.status_code} - {response.text[:200]}")
            except Exception as e:
                print(f"  ✗ Error creating {user['email']}: {e}")
        
        return created


async def login_user(email: str, password: str) -> str | None:
    """Login and get access token."""
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            # Login uses JSON with email field
            response = await client.post(
                f"{API_BASE}/api/v1/auth/login",
                json={"email": email, "password": password}
            )
            if response.status_code == 200:
                data = response.json()
                return data.get("access_token")
            else:
                print(f"  ✗ Login failed for {email}: {response.status_code} - {response.text[:100]}")
                return None
        except Exception as e:
            print(f"  ✗ Login error for {email}: {e}")
            return None


async def seed_user_data(token: str, user_email: str):
    """Seed demo data for a specific user."""
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.post(
                f"{API_BASE}/api/v1/dev/seed-demo-data",
                headers={"Authorization": f"Bearer {token}"}
            )
            if response.status_code == 200:
                data = response.json()
                created = data.get("data_created", {})
                print(f"  ✓ Seeded for {user_email}: {created.get('transactions', 0)} transactions, {created.get('budgets', 0)} budgets, {created.get('goals', 0)} goals")
                return True
            else:
                print(f"  ✗ Seed failed for {user_email}: {response.status_code} - {response.text[:200]}")
                return False
        except Exception as e:
            print(f"  ✗ Seed error for {user_email}: {e}")
            return False


async def seed_bulk_data():
    """Call the bulk seed endpoint (no auth required in dev mode)."""
    async with httpx.AsyncClient(timeout=60.0) as client:
        try:
            response = await client.post(f"{API_BASE}/api/v1/dev/seed-bulk-demo-data")
            if response.status_code == 200:
                data = response.json()
                results = data.get("results", [])
                success_count = sum(1 for r in results if r.get("status") == "success")
                print(f"✓ Bulk seed completed: {success_count}/{len(results)} users")
                for result in results:
                    status = "✓" if result.get("status") == "success" else "✗"
                    print(f"  {status} {result.get('profile')}: {result.get('transactions', 0)} transactions")
                return True
            elif response.status_code == 403:
                print("✗ Bulk seed endpoint is disabled (not in development mode)")
                return False
            else:
                print(f"✗ Bulk seed failed: {response.status_code} - {response.text[:200]}")
                return False
        except Exception as e:
            print(f"✗ Bulk seed error: {e}")
            return False


async def main():
    print("=" * 60)
    print("FinSight Demo Data Seeding Script")
    print("=" * 60)
    print()
    
    # Step 1: Health check
    print("Step 1: Checking service health...")
    if not await check_health():
        print("\nPlease ensure Docker containers are running:")
        print("  docker-compose up -d")
        sys.exit(1)
    print()
    
    # Step 2: Register test users
    print("Step 2: Registering test users...")
    await register_test_users()
    print()
    
    # Step 3: Try bulk seed first (fastest)
    print("Step 3: Seeding bulk demo data...")
    bulk_success = await seed_bulk_data()
    print()
    
    # Step 4: If bulk failed, try per-user seeding
    if not bulk_success:
        print("Step 4: Seeding data per user (fallback)...")
        for user in TEST_USERS:
            token = await login_user(user["email"], user["password"])
            if token:
                await seed_user_data(token, user["email"])
        print()
    
    print("=" * 60)
    print("Seeding complete!")
    print()
    print("Test accounts:")
    for user in TEST_USERS:
        print(f"  {user['email']} / {user['password']} ({user['profile']})")
    print()
    print("To login: POST /api/v1/auth/login with JSON {email, password}")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
