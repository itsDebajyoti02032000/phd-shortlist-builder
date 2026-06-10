"""Cleanup script to organize project for GitHub"""
import os
import shutil
from pathlib import Path

# Project root
root = Path(__file__).parent

# Create docs directory
docs_dir = root / "docs"
docs_dir.mkdir(exist_ok=True)

print("📁 Creating docs directory...")

# Move all MD files except README.md to docs/
md_files_to_move = [
    "ARCHITECTURE.md",
    "SETUP.md",
    "PROJECT_STRUCTURE.md",
    "DECISIONS.md",
    "schema.md",
    "FINAL_TEST.md"
]

for md_file in md_files_to_move:
    src = root / md_file
    if src.exists():
        dst = docs_dir / md_file
        shutil.move(str(src), str(dst))
        print(f"✓ Moved {md_file} → docs/")

# Delete test files
test_files = [
    "test_api.py",
    "quick_test.py",
    "run_test.py",
    "direct_api_test.py",
    "raw_api_test.py",
    "test_query.py",
    "detailed_api_test.py"
]

print("\n🗑️  Removing test files...")
for test_file in test_files:
    file_path = root / test_file
    if file_path.exists():
        file_path.unlink()
        print(f"✓ Deleted {test_file}")

# Remove Claude Code specific files
claude_files = [
    "cleanup.py"  # This script itself
]

print("\n🧹 Cleanup complete!")
print("\n📋 Final structure:")
print("├── README.md")
print("├── docs/")
print("│   ├── ARCHITECTURE.md")
print("│   ├── SETUP.md")
print("│   └── ...")
print("├── src/")
print("└── ...")
