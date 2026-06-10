"""Raw API test - see actual HTTP response"""
import requests
import os
from dotenv import load_dotenv
import json

load_dotenv()

api_key = os.getenv("SEMANTIC_SCHOLAR_API_KEY")

# Test the simplest possible query
url = "https://api.semanticscholar.org/graph/v1/author/search"
headers = {"x-api-key": api_key}
params = {"query": "Andrew Ng", "limit": 1}

print("Testing Semantic Scholar Author Search API")
print("=" * 60)
print(f"URL: {url}")
print(f"API Key: {api_key[:20]}...")
print(f"Query: {params['query']}")
print("\nSending request...")

response = requests.get(url, headers=headers, params=params, timeout=30)

print(f"\nStatus Code: {response.status_code}")
print(f"\nResponse Text:")
print(response.text)

if response.status_code == 200:
    data = response.json()
    print(f"\nParsed JSON:")
    print(json.dumps(data, indent=2))

    if "data" in data:
        print(f"\n✓ Found {len(data['data'])} results")
        if data['data']:
            print(f"First author: {data['data'][0].get('name')}")
    else:
        print("\n✗ No 'data' field in response")
else:
    print(f"\n✗ HTTP Error {response.status_code}")
