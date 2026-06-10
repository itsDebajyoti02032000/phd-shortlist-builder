# Quick Setup Guide

## Prerequisites
- Python 3.9+
- pip
- AWS Account with Bedrock access
- Semantic Scholar API key (free)

## Installation

### 1. Clone/Navigate to project
```bash
cd phd-shortlist-builder
```

### 2. Create virtual environment
```bash
python -m venv venv
```

### 3. Activate virtual environment
**Windows:**
```bash
venv\Scripts\activate
```

**Mac/Linux:**
```bash
source venv/bin/activate
```

### 4. Install dependencies
```bash
pip install -r requirements.txt
```

### 5. Configure environment
```bash
# Copy template
cp .env.example .env

# Edit .env with your credentials
```

Required in `.env`:
- `AWS_ACCESS_KEY_ID` - Your AWS access key
- `AWS_SECRET_ACCESS_KEY` - Your AWS secret key
- `SEMANTIC_SCHOLAR_API_KEY` - Get from https://www.semanticscholar.org/product/api
- `OPENALEX_EMAIL` - Your email for OpenAlex polite pool

### 6. Verify installation
```bash
python -c "import boto3, requests, faiss, sentence_transformers; print('✅ All good!')"
```

## What's Next?

After base setup:
1. ✅ Configuration files - DONE
2. 🔜 Database schema (schema.sql)
3. 🔜 API clients
4. 🔜 Core pipeline components

## File Overview

| File | Purpose |
|------|---------|
| `requirements.txt` | Python dependencies |
| `.env` | Secret keys (create from .env.example) |
| `.env.example` | Template for environment variables |
| `config.yaml` | System configuration |
| `.gitignore` | Git exclusions |

## Dependencies (8 core packages)

1. **boto3** - AWS Bedrock for Claude Opus 4.6
2. **requests** - Synchronous HTTP for API calls
3. **aiohttp** - Async HTTP for parallel API calls
4. **faiss-cpu** - Vector similarity search
5. **sentence-transformers** - Generate embeddings
6. **pydantic** - Data validation
7. **python-dotenv** - Load environment variables
8. **PyYAML** - Parse YAML config

## Minimal Resource Requirements

- **Disk**: ~2GB (for torch + sentence-transformers)
- **RAM**: ~4GB minimum
- **Network**: Internet for API calls
- **Time**: ~10 minutes installation (depends on internet speed)

## Troubleshooting

### torch installation fails
```bash
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
```

### faiss-cpu installation fails
```bash
conda install -c pytorch faiss-cpu
# OR
pip install faiss-cpu --no-cache-dir
```

### AWS credentials not found
Make sure `.env` file exists and contains:
```
AWS_ACCESS_KEY_ID=your_key
AWS_SECRET_ACCESS_KEY=your_secret
AWS_REGION=us-east-1
```
