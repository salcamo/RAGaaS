# AWS Deployment Guide

This guide covers deploying RAGaaS on AWS using various services.

## Architecture Options

### Option 1: ECS Fargate (Recommended for Production)

**Services Used:**
- Amazon ECS (Elastic Container Service) with Fargate
- Amazon ECR (Elastic Container Registry)
- Application Load Balancer
- Amazon ElastiCache (Redis)
- Self-hosted Weaviate on ECS or managed elsewhere

**Steps:**

1. **Build and Push Docker Image**

```bash
# Authenticate with ECR
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin <account-id>.dkr.ecr.us-east-1.amazonaws.com

# Build and tag
docker build -t ragaas:latest .
docker tag ragaas:latest <account-id>.dkr.ecr.us-east-1.amazonaws.com/ragaas:latest

# Push
docker push <account-id>.dkr.ecr.us-east-1.amazonaws.com/ragaas:latest
```

2. **Create Task Definition**

```json
{
  "family": "ragaas-task",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "2048",
  "memory": "4096",
  "containerDefinitions": [
    {
      "name": "ragaas-api",
      "image": "<account-id>.dkr.ecr.us-east-1.amazonaws.com/ragaas:latest",
      "portMappings": [{"containerPort": 8000}],
      "environment": [
        {"name": "ENVIRONMENT", "value": "production"},
        {"name": "WEAVIATE_URL", "value": "http://weaviate:8080"},
        {"name": "REDIS_URL", "value": "redis://elasticache-endpoint:6379"}
      ],
      "secrets": [
        {
          "name": "OPENAI_API_KEY",
          "valueFrom": "arn:aws:secretsmanager:region:account-id:secret:openai-key"
        }
      ],
      "logConfiguration": {
        "logDriver": "awslogs",
        "options": {
          "awslogs-group": "/ecs/ragaas",
          "awslogs-region": "us-east-1",
          "awslogs-stream-prefix": "api"
        }
      }
    }
  ]
}
```

3. **Create ECS Service**

```bash
aws ecs create-service \
  --cluster ragaas-cluster \
  --service-name ragaas-service \
  --task-definition ragaas-task \
  --desired-count 2 \
  --launch-type FARGATE \
  --network-configuration "awsvpcConfiguration={subnets=[subnet-xxx],securityGroups=[sg-xxx],assignPublicIp=ENABLED}" \
  --load-balancers "targetGroupArn=arn:aws:elasticloadbalancing:...,containerName=ragaas-api,containerPort=8000"
```

### Option 2: Lambda + API Gateway (Serverless)

Best for: Sporadic traffic, cost optimization

**Steps:**

1. **Package Application**

```bash
# Install AWS Lambda adapter
pip install mangum

# Update main.py
from mangum import Mangum
handler = Mangum(app)
```

2. **Deploy with AWS SAM**

```yaml
# template.yaml
AWSTemplateFormatVersion: '2010-09-09'
Transform: AWS::Serverless-2016-10-31

Resources:
  RAGaaSFunction:
    Type: AWS::Serverless::Function
    Properties:
      CodeUri: .
      Handler: src.main.handler
      Runtime: python3.11
      MemorySize: 2048
      Timeout: 60
      Environment:
        Variables:
          OPENAI_API_KEY: !Ref OpenAIKey
          WEAVIATE_URL: !Ref WeaviateEndpoint
      Events:
        ApiEvent:
          Type: Api
          Properties:
            Path: /{proxy+}
            Method: ANY
```

```bash
sam build
sam deploy --guided
```

## Cost Estimates

### ECS Fargate
- 2 x 2vCPU, 4GB tasks: ~$100/month
- Application Load Balancer: ~$25/month
- ElastiCache (cache.t3.micro): ~$15/month
- **Total: ~$140/month**

### Lambda
- 1M requests/month, 512MB, 5s avg: ~$20/month
- API Gateway: ~$3.50/1M requests
- **Total: ~$25/month** (for moderate usage)

## Security Best Practices

1. **Use AWS Secrets Manager for API keys**
2. **Enable VPC for private networking**
3. **Use WAF for API protection**
4. **Enable CloudWatch Logs**
5. **Use IAM roles, not access keys**

## Monitoring

```bash
# CloudWatch Logs Insights Query
fields @timestamp, @message
| filter @message like /error/
| sort @timestamp desc
| limit 100
```

## Scaling

- **ECS**: Configure auto-scaling based on CPU/memory
- **Lambda**: Automatic scaling, set concurrency limits
- **Redis**: Use ElastiCache cluster mode for horizontal scaling

## Backup & DR

- Use RDS snapshots for data persistence
- Multi-AZ deployments for high availability
- Cross-region replication for disaster recovery

