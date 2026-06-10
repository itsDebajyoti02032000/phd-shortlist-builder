"""
Test API clients directly
"""
import sys
import os
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from dotenv import load_dotenv
from apis.semantic_scholar import SemanticScholarAPI
from apis.openalex import OpenAlexAPI

# Load environment
load_dotenv()

print("=" * 60)
print("TESTING SEMANTIC SCHOLAR API")
print("=" * 60)

ss_api_key = os.getenv("SEMANTIC_SCHOLAR_API_KEY")
print(f"API Key: {ss_api_key[:20]}..." if ss_api_key else "No API key found!")

ss_api = SemanticScholarAPI(api_key=ss_api_key)

# Test simple query
test_query = "machine learning"
print(f"\nSearching for: '{test_query}'")
results = ss_api.search_authors(test_query, limit=5)
print(f"Results: {len(results)}")

if results:
    print("\nFirst result:")
    first = results[0]
    print(f"  Name: {first.get('name')}")
    print(f"  H-Index: {first.get('hIndex')}")
    print(f"  Papers: {first.get('paperCount')}")
    print(f"  Affiliations: {first.get('affiliations')}")
else:
    print("No results from Semantic Scholar!")

print("\n" + "=" * 60)
print("TESTING OPENALEX API")
print("=" * 60)

oa_email = os.getenv("OPENALEX_EMAIL")
print(f"Email: {oa_email}")

oa_api = OpenAlexAPI(email=oa_email)

# Test simple query
print(f"\nSearching for: '{test_query}'")
results = oa_api.search_authors(test_query, per_page=5)
print(f"Results: {len(results)}")

if results:
    print("\nFirst result:")
    first = results[0]
    print(f"  ID: {first.get('id')}")
    print(f"  Name: {first.get('display_name')}")
    print(f"  Works count: {first.get('works_count')}")
    print(f"  Cited by: {first.get('cited_by_count')}")
else:
    print("No results from OpenAlex!")

print("\n" + "=" * 60)
print("TEST COMPLETE")
print("=" * 60)
