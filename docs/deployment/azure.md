# Azure Deployment Guide

Deploy RAGaaS on Microsoft Azure using Container Apps, AKS, or Virtual Machines.

## Option 1: Azure Container Apps (Recommended)

**Why Container Apps:**
- Fully managed serverless containers
- Auto-scales to zero
- Built-in HTTPS/SSL
- Simpler than AKS
- Pay-per-use pricing

**Steps:**

### 1. Prerequisites

```bash
# Install Azure CLI
curl -sL https://aka.ms/InstallAzureCLIDeb | sudo bash

# Login
az login

# Set subscription
az account set --subscription "Your-Subscription-Name"

# Install Container Apps extension
az extension add --name containerapp --upgrade
```

### 2. Create Resource Group

```bash
RESOURCE_GROUP="ragaas-rg"
LOCATION="westeurope"  # or your preferred region

az group create \
  --name $RESOURCE_GROUP \
  --location $LOCATION
```

### 3. Create Container Apps Environment

```bash
ENVIRONMENT="ragaas-env"

az containerapp env create \
  --name $ENVIRONMENT \
  --resource-group $RESOURCE_GROUP \
  --location $LOCATION
```

### 4. Create Azure Container Registry (ACR)

```bash
ACR_NAME="ragaasacr"  # must be unique globally

az acr create \
  --resource-group $RESOURCE_GROUP \
  --name $ACR_NAME \
  --sku Basic

# Enable admin access (for development)
az acr update -n $ACR_NAME --admin-enabled true

# Get credentials
az acr credential show --name $ACR_NAME
```

### 5. Build and Push Docker Image

```bash
# Login to ACR
az acr login --name $ACR_NAME

# Build and push
docker build -t $ACR_NAME.azurecr.io/ragaas:latest .
docker push $ACR_NAME.azurecr.io/ragaas:latest
```

### 6. Create Azure Cache for Redis

```bash
REDIS_NAME="ragaas-redis"

az redis create \
  --name $REDIS_NAME \
  --resource-group $RESOURCE_GROUP \
  --location $LOCATION \
  --sku Basic \
  --vm-size c0 \
  --enable-non-ssl-port

# Get connection string
az redis list-keys --name $REDIS_NAME --resource-group $RESOURCE_GROUP
```

### 7. Deploy Weaviate (on Azure VM or Container)

**Option A: Container Instance**

```bash
az container create \
  --resource-group $RESOURCE_GROUP \
  --name ragaas-weaviate \
  --image semitechnologies/weaviate:1.27.0 \
  --cpu 2 \
  --memory 4 \
  --ports 8080 50051 \
  --environment-variables \
    QUERY_DEFAULTS_LIMIT=25 \
    AUTHENTICATION_ANONYMOUS_ACCESS_ENABLED='true' \
    PERSISTENCE_DATA_PATH='/var/lib/weaviate' \
    DEFAULT_VECTORIZER_MODULE='none' \
    CLUSTER_HOSTNAME='node1' \
    ENABLE_MODULES='' \
  --ip-address Public \
  --dns-name-label ragaas-weaviate
```

### 8. Create Key Vault for Secrets

```bash
KEYVAULT_NAME="ragaas-kv"

az keyvault create \
  --name $KEYVAULT_NAME \
  --resource-group $RESOURCE_GROUP \
  --location $LOCATION

# Store secrets
az keyvault secret set \
  --vault-name $KEYVAULT_NAME \
  --name "openai-api-key" \
  --value "your-openai-key"

az keyvault secret set \
  --vault-name $KEYVAULT_NAME \
  --name "anthropic-api-key" \
  --value "your-anthropic-key"
```

### 9. Deploy Container App

```bash
APP_NAME="ragaas-api"

# Get ACR credentials
ACR_USERNAME=$(az acr credential show -n $ACR_NAME --query username -o tsv)
ACR_PASSWORD=$(az acr credential show -n $ACR_NAME --query passwords[0].value -o tsv)

# Get Redis connection string
REDIS_KEY=$(az redis list-keys --name $REDIS_NAME --resource-group $RESOURCE_GROUP --query primaryKey -o tsv)
REDIS_URL="rediss://:${REDIS_KEY}@${REDIS_NAME}.redis.cache.windows.net:6380"

# Get Weaviate URL
WEAVIATE_FQDN=$(az container show --name ragaas-weaviate --resource-group $RESOURCE_GROUP --query ipAddress.fqdn -o tsv)
WEAVIATE_URL="http://${WEAVIATE_FQDN}:8080"

# Deploy
az containerapp create \
  --name $APP_NAME \
  --resource-group $RESOURCE_GROUP \
  --environment $ENVIRONMENT \
  --image $ACR_NAME.azurecr.io/ragaas:latest \
  --registry-server $ACR_NAME.azurecr.io \
  --registry-username $ACR_USERNAME \
  --registry-password $ACR_PASSWORD \
  --target-port 8000 \
  --ingress external \
  --min-replicas 0 \
  --max-replicas 10 \
  --cpu 2 \
  --memory 4Gi \
  --env-vars \
    ENVIRONMENT=production \
    WEAVIATE_URL=$WEAVIATE_URL \
    REDIS_URL=$REDIS_URL \
  --secrets \
    openai-api-key=keyvaultref:https://${KEYVAULT_NAME}.vault.azure.net/secrets/openai-api-key,identityref:/subscriptions/YOUR-SUB-ID/resourcegroups/${RESOURCE_GROUP}/providers/Microsoft.ManagedIdentity/userAssignedIdentities/YOUR-IDENTITY
```

### 10. Get Application URL

```bash
az containerapp show \
  --name $APP_NAME \
  --resource-group $RESOURCE_GROUP \
  --query properties.configuration.ingress.fqdn \
  --output tsv
```

## Option 2: Azure Kubernetes Service (AKS)

**When to use:** Need advanced orchestration, existing K8s infrastructure

### 1. Create AKS Cluster

```bash
CLUSTER_NAME="ragaas-aks"

az aks create \
  --resource-group $RESOURCE_GROUP \
  --name $CLUSTER_NAME \
  --node-count 2 \
  --node-vm-size Standard_D2s_v3 \
  --enable-managed-identity \
  --generate-ssh-keys \
  --attach-acr $ACR_NAME

# Get credentials
az aks get-credentials \
  --resource-group $RESOURCE_GROUP \
  --name $CLUSTER_NAME
```

### 2. Deploy with Helm (create helm chart)

```yaml
# values.yaml
replicaCount: 2

image:
  repository: ragaasacr.azurecr.io/ragaas
  tag: latest
  pullPolicy: Always

service:
  type: LoadBalancer
  port: 80
  targetPort: 8000

env:
  - name: ENVIRONMENT
    value: production
  - name: WEAVIATE_URL
    value: http://weaviate:8080
  - name: REDIS_URL
    valueFrom:
      secretKeyRef:
        name: ragaas-secrets
        key: redis-url

resources:
  requests:
    memory: "2Gi"
    cpu: "1"
  limits:
    memory: "4Gi"
    cpu: "2"

autoscaling:
  enabled: true
  minReplicas: 2
  maxReplicas: 10
  targetCPUUtilizationPercentage: 70
```

```bash
# Deploy
kubectl apply -f k8s/

# Or with Helm
helm install ragaas ./helm/ragaas -f values.yaml
```

## Option 3: Azure Virtual Machine

**When to use:** Maximum control, testing, development

### 1. Create VM

```bash
VM_NAME="ragaas-vm"

az vm create \
  --resource-group $RESOURCE_GROUP \
  --name $VM_NAME \
  --image Ubuntu2204 \
  --size Standard_D2s_v3 \
  --admin-username azureuser \
  --generate-ssh-keys \
  --public-ip-sku Standard

# Open port 8000
az vm open-port \
  --resource-group $RESOURCE_GROUP \
  --name $VM_NAME \
  --port 8000
```

### 2. SSH and Setup

```bash
# Get public IP
PUBLIC_IP=$(az vm show -d -g $RESOURCE_GROUP -n $VM_NAME --query publicIps -o tsv)

# SSH into VM
ssh azureuser@$PUBLIC_IP

# On VM: Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker $USER
sudo systemctl enable docker
sudo systemctl start docker

# Install Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose

# Clone and deploy
git clone https://github.com/salcamo/RAGaaS.git
cd RAGaaS
cp .env.example .env
nano .env  # Add your API keys

# Start services
docker-compose -f docker-compose.prod.yml up -d
```

## Cost Estimates

### Container Apps (Recommended for production)
- Container Apps (2 vCPU, 4GB): ~$60/month
- Azure Cache for Redis (Basic C0): ~$15/month
- Container Instance (Weaviate): ~$40/month
- Container Registry: ~$5/month
- **Total**: **~$120/month**

### AKS (For scale)
- AKS cluster management: Free
- 2 x Standard_D2s_v3 nodes: ~$140/month
- Azure Cache for Redis: ~$15/month
- Load Balancer: ~$20/month
- **Total**: **~$175/month**

### Virtual Machine (Development)
- Standard_D2s_v3: ~$70/month
- Public IP: ~$4/month
- Storage: ~$5/month
- **Total**: **~$80/month**

## Monitoring with Azure Monitor

### Enable Application Insights

```bash
APPINSIGHTS_NAME="ragaas-insights"

az monitor app-insights component create \
  --app $APPINSIGHTS_NAME \
  --location $LOCATION \
  --resource-group $RESOURCE_GROUP \
  --application-type web

# Get instrumentation key
INSTRUMENTATION_KEY=$(az monitor app-insights component show \
  --app $APPINSIGHTS_NAME \
  --resource-group $RESOURCE_GROUP \
  --query instrumentationKey -o tsv)

# Add to Container App
az containerapp update \
  --name $APP_NAME \
  --resource-group $RESOURCE_GROUP \
  --set-env-vars \
    APPLICATIONINSIGHTS_CONNECTION_STRING="InstrumentationKey=${INSTRUMENTATION_KEY}"
```

### View Logs

```bash
# Container App logs
az containerapp logs show \
  --name $APP_NAME \
  --resource-group $RESOURCE_GROUP \
  --follow

# Application Insights queries
az monitor app-insights query \
  --app $APPINSIGHTS_NAME \
  --resource-group $RESOURCE_GROUP \
  --analytics-query "requests | summarize count() by resultCode"
```

## Custom Domain & SSL

### Add Custom Domain

```bash
CUSTOM_DOMAIN="api.yourdomain.com"

# Add domain to Container App
az containerapp hostname add \
  --name $APP_NAME \
  --resource-group $RESOURCE_GROUP \
  --hostname $CUSTOM_DOMAIN

# Get verification ID
az containerapp hostname list \
  --name $APP_NAME \
  --resource-group $RESOURCE_GROUP

# Add TXT record to your DNS:
# Name: asuid.api
# Value: <verification-id>

# Bind certificate (auto-managed)
az containerapp hostname bind \
  --name $APP_NAME \
  --resource-group $RESOURCE_GROUP \
  --hostname $CUSTOM_DOMAIN \
  --validation-method CNAME
```

## CI/CD with Azure DevOps

### Create Pipeline (azure-pipelines.yml)

```yaml
trigger:
  - main

pool:
  vmImage: 'ubuntu-latest'

variables:
  acrName: 'ragaasacr'
  imageName: 'ragaas'
  resourceGroup: 'ragaas-rg'
  containerAppName: 'ragaas-api'

stages:
- stage: Build
  jobs:
  - job: BuildAndPush
    steps:
    - task: Docker@2
      inputs:
        containerRegistry: '$(acrName)'
        repository: '$(imageName)'
        command: 'buildAndPush'
        Dockerfile: '**/Dockerfile'
        tags: |
          $(Build.BuildId)
          latest

- stage: Deploy
  jobs:
  - job: DeployToAzure
    steps:
    - task: AzureCLI@2
      inputs:
        azureSubscription: 'Azure-Subscription'
        scriptType: 'bash'
        scriptLocation: 'inlineScript'
        inlineScript: |
          az containerapp update \
            --name $(containerAppName) \
            --resource-group $(resourceGroup) \
            --image $(acrName).azurecr.io/$(imageName):$(Build.BuildId)
```

## Security Best Practices

1. **Use Managed Identities** instead of passwords
2. **Store secrets in Key Vault** (never in environment variables)
3. **Enable Azure Defender** for Container Apps
4. **Use Private Endpoints** for Redis and Weaviate
5. **Configure Network Security Groups** (NSGs)
6. **Enable Azure DDoS Protection** for production
7. **Use Azure Front Door** for global distribution

## Backup & Disaster Recovery

### Backup Strategy

```bash
# Enable point-in-time backup for Redis
az redis patch-schedule create \
  --name $REDIS_NAME \
  --resource-group $RESOURCE_GROUP \
  --schedule-entries '[{"dayOfWeek":"Everyday","startHourUtc":"3","maintenanceWindow":"PT5H"}]'

# Snapshot Weaviate data (if using VM)
az vm disk create \
  --resource-group $RESOURCE_GROUP \
  --name ragaas-weaviate-snapshot \
  --source /subscriptions/.../disks/weaviate-data
```

### Disaster Recovery

- **Multi-region deployment** with Azure Traffic Manager
- **Geo-replication** for Redis (Premium tier)
- **Automated backups** with Azure Backup
- **Monitoring** with Azure Monitor alerts

## Scaling

### Auto-scaling Rules

```bash
# Configure auto-scaling for Container Apps
az containerapp update \
  --name $APP_NAME \
  --resource-group $RESOURCE_GROUP \
  --min-replicas 1 \
  --max-replicas 20 \
  --scale-rule-name http-rule \
  --scale-rule-type http \
  --scale-rule-http-concurrency 10
```

## Troubleshooting

### View Container Logs

```bash
az containerapp logs show \
  --name $APP_NAME \
  --resource-group $RESOURCE_GROUP \
  --tail 100
```

### Check Health

```bash
FQDN=$(az containerapp show --name $APP_NAME --resource-group $RESOURCE_GROUP --query properties.configuration.ingress.fqdn -o tsv)
curl https://$FQDN/health
```

### Common Issues

1. **Container won't start**: Check environment variables and secrets
2. **Can't connect to Redis**: Verify Redis firewall rules, use SSL port 6380
3. **Weaviate timeout**: Increase container memory, check network connectivity
4. **High latency**: Enable CDN with Azure Front Door

## Best Practices for Azure

1. **Use Container Apps** for simplicity and cost-effectiveness
2. **Store secrets in Key Vault** with managed identities
3. **Enable Application Insights** for monitoring
4. **Use Azure Cache for Redis** (Premium for production)
5. **Deploy in multiple regions** for high availability
6. **Use Azure Front Door** for global load balancing
7. **Enable auto-scaling** based on CPU and request metrics
8. **Regular backups** of Weaviate data

## Support Resources

- [Azure Container Apps Documentation](https://docs.microsoft.com/azure/container-apps/)
- [Azure CLI Reference](https://docs.microsoft.com/cli/azure/)
- [Azure Redis Cache](https://docs.microsoft.com/azure/azure-cache-for-redis/)
- [Azure Monitor](https://docs.microsoft.com/azure/azure-monitor/)

---

**Recommendation**: Start with **Azure Container Apps** for the best balance of simplicity, cost, and features. Scale to AKS only if you need advanced Kubernetes features.

