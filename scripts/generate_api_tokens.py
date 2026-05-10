#!/usr/bin/env python3
"""
Print suggested secrets for IAS API auth (.env).

Supervisor token = whatever you set as IAS_API_TOKEN (the app does NOT mint it).
Admin token = IAS_ADMIN_TOKEN (required for DELETE and bulk ZIP).

Usage:
  python scripts/generate_api_tokens.py
"""
import secrets


def main():
    print("# Add to .env (keep private — never commit)")
    print(f"IAS_API_TOKEN={secrets.token_urlsafe(32)}")
    print(f"IAS_ADMIN_TOKEN={secrets.token_urlsafe(32)}")
    print("# IAS_API_TOKEN_ROLE=supervisor   # or viewer for read-only API when protect_reads is on")


if __name__ == "__main__":
    main()
