# GCP Deployment Guide

Deploy RAGaaS on Google Cloud Platform using Cloud Run, GKE, or Compute Engine.

## Option 1: Cloud Run (Recommended)

**Why Cloud Run:**
- Fully managed, serverless
- Auto-scales to zero
- Pay-per-use pricing
- Simple deployment

**Steps:**

1. **Build and Push to Artifact Registry**

```bash
# Configure Docker for GCP
gcloud auth configure-docker europe-west1-docker.pkg.dev

# Build
docker build -t ragaas:latest .

# Tag for Artifact Registry
docker tag ragaas:latest \
  europe-west1-docker.pkg.dev/PROJECT_ID/ragaas/api:latest

# Push
docker push europe-west1-docker.pkg.dev/PROJECT_ID/ragaas/api:latest
```

2. **Deploy to Cloud Run**

```bash
gcloud run deploy ragaas-api \
  --image europe-west1-docker.pkg.dev/PROJECT_ID/ragaas/api:latest \
  --platform managed \
  --region europe-west1 \
  --allow-unauthenticated \
  --memory 4Gi \
  --cpu 2 \
  --timeout 60 \
  --concurrency 80 \
  --min-instances 0 \
  --max-instances 10 \
  --set-env-vars ENVIRONMENT=production \
  --set-secrets OPENAI_API_KEY=openai-key:latest,REDIS_URL=redis-url:latest
```

3. **Set up Redis with Memorystore**

```bash
gcloud redis instances create ragaas-cache \
  --size=1 \
  --region=europe-west1 \
  --redis-version=redis_7_0 \
  --network=default
```

4. **Connect via VPC Connector**

```bash
gcloud compute networks vpc-access connectors create ragaas-connector \
  --region=europe-west1 \
  --range=10.8.0.0/28

# Update Cloud Run service
gcloud run services update ragaas-api \
  --vpc-connector ragaas-connector \
  --vpc-egress all-traffic
```

## Option 2: GKE (Kubernetes)

**When to use:** Need fine-grained control, already using Kubernetes

```bash
# Create GKE cluster
gcloud container clusters create ragaas-cluster \
  --num-nodes=2 \
  --machine-type=n1-standard-2 \
  --region=europe-west1

# Deploy using kubectl
kubectl apply -f k8s/
```

## Option 3: Compute Engine

**When to use:** Maximum control, custom requirements

```bash
# Create VM
gcloud compute instances create ragaas-vm \
  --machine-type=n1-standard-2 \
  --zone=europe-west1-b \
  --image-family=ubuntu-2204-lts \
  --image-project=ubuntu-os-cloud \
  --boot-disk-size=50GB

# SSH and setup
gcloud compute ssh ragaas-vm --zone=europe-west1-b

# On VM
sudo apt update
sudo apt install docker.io docker-compose
git clone https://github.com/salcamo/RAGaaS.git
cd RAGaaS
docker-compose -f docker-compose.prod.yml up -d
```

## Cost Estimates

### Cloud Run (Recommended)
- CPU: $0.00002400/vCPU-second
- Memory: $0.00000250/GiB-second
- Requests: $0.40/million
- **Estimate**: $30-100/month depending on usage

### GKE
- Cluster management: $74/month
- Nodes (2 x n1-standard-2): ~$100/month
- **Total**: ~$175/month minimum

### Compute Engine
- n1-standard-2: ~$50/month
- Networking: ~$10/month
- **Total**: ~$60/month

## Secrets Management

```bash
# Create secrets
echo -n "sk-your-key" | gcloud secrets create openai-key --data-file=-

# Grant Cloud Run access
gcloud secrets add-iam-policy-binding openai-key \
  --member=serviceAccount:PROJECT_NUMBER-compute@developer.gserviceaccount.com \
  --role=roles/secretmanager.secretAccessor
```

## Monitoring with Cloud Operations

```python
# Enable structured logging
import logging
import google.cloud.logging

client = google.cloud.logging.Client()
client.setup_logging()
```

## CI/CD with Cloud Build

```yaml
# cloudbuild.yaml
steps:
  - name: 'gcr.io/cloud-builders/docker'
    args: ['build', '-t', '${_IMAGE_NAME}', '.']
  
  - name: 'gcr.io/cloud-builders/docker'
    args: ['push', '${_IMAGE_NAME}']
  
  - name: 'gcr.io/google.com/cloudsdktool/cloud-sdk'
    entrypoint: gcloud
    args:
      - 'run'
      - 'deploy'
      - 'ragaas-api'
      - '--image=${_IMAGE_NAME}'
      - '--region=europe-west1'
      - '--platform=managed'

substitutions:
  _IMAGE_NAME: 'europe-west1-docker.pkg.dev/${PROJECT_ID}/ragaas/api:${SHORT_SHA}'
```

## Domain Mapping

```bash
gcloud run domain-mappings create \
  --service ragaas-api \
  --domain api.yourdomain.com \
  --region europe-west1
```

## Best Practices

1. Use Secret Manager for API keys
2. Enable Cloud Armor for DDoS protection
3. Use Cloud CDN for static assets
4. Enable Cloud Monitoring and Logging
5. Use Cloud Load Balancing for multi-region

