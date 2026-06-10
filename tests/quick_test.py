"""Quick test - just check if APIs return results"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "src"))

import os
from dotenv import load_dotenv
load_dotenv()

import requests

# Test Semantic Scholar directly
api_key = os.getenv("SEMANTIC_SCHOLAR_API_KEY")
print(f"API Key (first 10 chars): {api_key[:10] if api_key else 'NONE'}")
print(f"API Key length: {len(api_key) if api_key else 0}")

url = "https://api.semanticscholar.org/graph/v1/author/search"
headers = {"x-api-key": api_key} if api_key else {}
params = {"query": "deep learning", "limit": 5}

print(f"\nTesting Semantic Scholar API...")
print(f"URL: {url}")
print(f"Headers: {headers}")
print(f"Params: {params}")

try:
    response = requests.get(url, headers=headers, params=params, timeout=30)
    print(f"Status code: {response.status_code}")

    if response.status_code == 200:
        data = response.json()
        print(f"Data keys: {data.keys()}")
        if "data" in data:
            print(f"Number of results: {len(data['data'])}")
            if data['data']:
                print(f"First author: {data['data'][0].get('name')}")
                print("✓ Semantic Scholar API working!")
        else:
            print(f"Response: {data}")
    else:
        print(f"Error: {response.text[:200]}")
except Exception as e:
    print(f"Exception: {e}")

# Test OpenAlex
print(f"\n{'='*60}")
print("Testing OpenAlex API...")
email = os.getenv("OPENALEX_EMAIL")
url2 = "https://api.openalex.org/authors"
params2 = {"search": "deep learning", "per-page": 5, "mailto": email}

try:
    response2 = requests.get(url2, params=params2, timeout=30)
    print(f"Status code: {response2.status_code}")

    if response2.status_code == 200:
        data2 = response2.json()
        print(f"Data keys: {data2.keys()}")
        if "results" in data2:
            print(f"Number of results: {len(data2['results'])}")
            if data2['results']:
                print(f"First author: {data2['results'][0].get('display_name')}")
                print("✓ OpenAlex API working!")
        else:
            print(f"Response: {data2}")
    else:
        print(f"Error: {response2.text[:200]}")
except Exception as e:
    print(f"Exception: {e}")

print("\nDone!")
