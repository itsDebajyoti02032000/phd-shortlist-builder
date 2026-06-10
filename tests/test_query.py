"""Test the actual queries being used"""
import requests
import os
from dotenv import load_dotenv
import time

load_dotenv()

api_key = os.getenv("SEMANTIC_SCHOLAR_API_KEY")

# Test the queries from the pipeline
test_queries = [
    "Medical Image Analysis with Deep Learning",
    "deep learning medical imaging",
    "medical imaging",
    "Andrew Ng"
]

for query in test_queries:
    print(f"\nQuery: '{query}'")
    print("-" * 60)

    response = requests.get(
        "https://api.semanticscholar.org/graph/v1/author/search",
        headers={"x-api-key": api_key},
        params={"query": query, "limit": 3},
        timeout=30
    )

    if response.status_code == 200:
        data = response.json()
        count = len(data.get('data', []))
        print(f"Results: {count}")
        if count > 0:
            for i, author in enumerate(data['data'], 1):
                print(f"  {i}. {author.get('name')}")
    else:
        print(f"Error: {response.status_code}")

    time.sleep(1.1)  # Rate limit
