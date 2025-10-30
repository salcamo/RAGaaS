#!/bin/bash

# RAGaaS API Examples using cURL

BASE_URL="http://localhost:8000"

echo "======================================"
echo "RAGaaS API Examples"
echo "======================================"

# 1. Health Check
echo -e "\n1. Health Check"
echo "---------------------"
curl -X GET "$BASE_URL/health" | jq '.'

# 2. Upload Document
echo -e "\n2. Upload Document"
echo "---------------------"
curl -X POST "$BASE_URL/api/v1/documents/upload" \
  -F "file=@sample.pdf" \
  -F "project_id=demo" \
  -F "embedding_provider=openai" | jq '.'

# 3. Query Documents
echo -e "\n3. Query Documents"
echo "---------------------"
curl -X POST "$BASE_URL/api/v1/query" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What is the main topic?",
    "top_k": 3,
    "similarity_threshold": 0.7,
    "use_cache": true,
    "project_id": "demo"
  }' | jq '.'

# 4. Search Documents (no generation)
echo -e "\n4. Search Documents"
echo "---------------------"
curl -X GET "$BASE_URL/api/v1/search?query=main%20topic&top_k=5&similarity_threshold=0.7" | jq '.'

# 5. Streaming Query
echo -e "\n5. Streaming Query"
echo "---------------------"
curl -X POST "$BASE_URL/api/v1/query/stream" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Summarize the key points",
    "top_k": 5
  }'

# 6. Get Document Stats
echo -e "\n6. Document Statistics"
echo "---------------------"
curl -X GET "$BASE_URL/api/v1/documents/stats" | jq '.'

# 7. Delete Document
echo -e "\n7. Delete Document"
echo "---------------------"
DOCUMENT_ID="your-document-id-here"
curl -X DELETE "$BASE_URL/api/v1/documents/$DOCUMENT_ID" | jq '.'

echo -e "\n======================================"
echo "Examples Complete"
echo "======================================"

