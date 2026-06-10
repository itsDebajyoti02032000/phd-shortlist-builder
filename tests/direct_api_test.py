"""Direct API test to see what's happening"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "src"))

import os
from dotenv import load_dotenv
load_dotenv()

from apis.semantic_scholar import SemanticScholarAPI

# Get API key
api_key = os.getenv("SEMANTIC_SCHOLAR_API_KEY")
print(f"API Key: {api_key[:20]}..." if api_key else "No API key!")
print(f"API Key length: {len(api_key)}")

# Create API client
print("\nCreating Semantic Scholar API client...")
ss_api = SemanticScholarAPI(api_key=api_key)

# Test with simple query
queries_to_test = [
    "machine learning healthcare",
    "deep learning medical imaging",
    "computer vision diagnosis"
]

for query in queries_to_test:
    print(f"\n{'='*60}")
    print(f"Testing query: '{query}'")
    print('='*60)

    try:
        results = ss_api.search_authors(query, limit=5)
        print(f"✓ Found {len(results)} results")

        if results:
            print("\nFirst result:")
            first = results[0]
            print(f"  Name: {first.get('name')}")
            print(f"  H-Index: {first.get('hIndex')}")
            print(f"  Papers: {first.get('paperCount')}")
            print(f"  Affiliations: {first.get('affiliations')}")
        else:
            print("✗ No results returned from API")

    except Exception as e:
        print(f"✗ Error: {e}")
        import traceback
        traceback.print_exc()

print("\n" + "="*60)
print("Test complete!")
