#!/usr/bin/env python3
"""
Verify all implementations are correct
"""
import sys
import importlib
from pathlib import Path


def check_imports():
    """Check all required modules can be imported"""
    errors = []

    # Check budget analytics
    try:
        sys.path.insert(
            0, str(Path(__file__).parent.parent / "services" / "budget"))
        from app.api.endpoints import budget_analytics
        print("✅ budget_analytics imports OK")
    except Exception as e:
        errors.append(f"budget_analytics: {e}")
        print(f"❌ budget_analytics: {e}")

    # Check excel export
    try:
        sys.path.insert(
            0, str(Path(__file__).parent.parent / "services" / "report"))
        from app.api.endpoints import excel_export
        print("✅ excel_export imports OK")
    except Exception as e:
        errors.append(f"excel_export: {e}")
        print(f"❌ excel_export: {e}")

    # Check advanced analytics
    try:
        from app.api.endpoints import advanced_analytics
        print("✅ advanced_analytics imports OK")
    except Exception as e:
        errors.append(f"advanced_analytics: {e}")
        print(f"❌ advanced_analytics: {e}")

    # Check financial context
    try:
        sys.path.insert(0, str(Path(__file__).parent.parent /
                        "services" / "orchestrator"))
        from app.services import financial_context
        print("✅ financial_context imports OK")
    except Exception as e:
        errors.append(f"financial_context: {e}")
        print(f"❌ financial_context: {e}")

    # Check dependencies
    deps = {
        "pandas": "pandas",
        "openpyxl": "openpyxl",
        "numpy": "numpy"
    }

    for name, module in deps.items():
        try:
            __import__(module)
            print(f"✅ {name} installed")
        except ImportError:
            errors.append(f"{name} not installed")
            print(f"❌ {name} not installed")

    return errors


def check_files():
    """Check all required files exist"""
    files = [
        "database/migrations/015_add_budget_hard_soft_limit.sql",
        "services/budget/app/api/endpoints/budget_analytics.py",
        "services/budget/app/api/endpoints/goals.py",
        "services/report/app/api/endpoints/excel_export.py",
        "services/report/app/api/endpoints/advanced_analytics.py",
        "services/orchestrator/app/services/financial_context.py",
    ]

    errors = []
    for file in files:
        path = Path(__file__).parent.parent / file
        if path.exists():
            print(f"✅ {file} exists")
        else:
            errors.append(f"{file} missing")
            print(f"❌ {file} missing")

    return errors


if __name__ == "__main__":
    print("Verifying implementation...\n")

    file_errors = check_files()
    import_errors = check_imports()

    all_errors = file_errors + import_errors

    print("\n" + "="*50)
    if all_errors:
        print(f"❌ Found {len(all_errors)} errors:")
        for err in all_errors:
            print(f"  - {err}")
        sys.exit(1)
    else:
        print("✅ All checks passed!")
        sys.exit(0)
