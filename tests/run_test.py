#!/usr/bin/env python
"""Simple runner to see actual errors"""
import sys
import traceback

try:
    print("Starting...")
    print(f"Python: {sys.version}")
    print(f"CWD: {sys.path[0]}")

    print("\nImporting main...")
    from main import ShortlistBuilder

    print("\nInitializing builder...")
    builder = ShortlistBuilder(config_path="config.yaml")

    print("\nRunning pipeline...")
    result = builder.run("sample_input/student_profile_example.json")

    print(f"\n✓ SUCCESS! Matches: {result.get('total_matches', 0)}")

except Exception as e:
    print(f"\n✗ ERROR: {e}")
    print("\nFull traceback:")
    traceback.print_exc()
    sys.exit(1)
