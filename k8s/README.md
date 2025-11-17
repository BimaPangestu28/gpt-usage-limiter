# Kubernetes Deployment Guide

This guide explains how to deploy the GPT Usage Limiter application to a Kubernetes cluster.

## Prerequisites

- Kubernetes cluster (1.19+)
- `kubectl` configured to access your cluster
- NGINX Ingress Controller installed
- cert-manager installed (for automatic SSL certificates)
- Access to push images to a container registry (GitHub Container Registry by default)

## Architecture

The application consists of two main components:

- **Backend**: Rust/Axum API server (Port 8000)
- **Frontend**: Next.js web application (Port 3000)

## Quick Start

### 1. Configure GitHub Secrets

Add these secrets to your GitHub repository (Settings → Secrets and variables → Actions):

```bash
KUBECONFIG          # Base64-encoded kubeconfig file
JWT_SECRET          # Random string for JWT signing (generate with: openssl rand -base64 32)
ADMIN_PASSWORD      # Admin user password
```

To encode your kubeconfig:
```bash
cat ~/.kube/config | base64 -w 0
```

### 2. Update Configuration

Edit the following files with your specific values:

**k8s/ingress.yaml**:
```yaml
# Replace 'gpt-limiter.yourdomain.com' with your actual domain
```

**k8s/configmap.yaml**:
```yaml
# Verify NEXT_PUBLIC_API_URL points to your backend service
# If using external domain: https://your-domain.com/api
```

**k8s/backend-deployment.yaml** and **k8s/frontend-deployment.yaml**:
```yaml
# Replace 'YOUR_USERNAME' with your GitHub username
image: ghcr.io/YOUR_USERNAME/gpt-usage-limiter-backend:latest
```

### 3. Initial Deployment

#### Option A: Using GitHub Actions (Recommended)

1. Go to Actions → "Initial Kubernetes Setup"
2. Click "Run workflow"
3. Wait for completion

#### Option B: Manual Deployment

```bash
# Apply all manifests in order
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/secret.yaml
kubectl apply -f k8s/pvc.yaml
kubectl apply -f k8s/backend-deployment.yaml
kubectl apply -f k8s/backend-service.yaml
kubectl apply -f k8s/frontend-deployment.yaml
kubectl apply -f k8s/frontend-service.yaml
kubectl apply -f k8s/ingress.yaml
```

### 4. Verify Deployment

```bash
# Check all resources
kubectl get all -n gpt-usage-limiter

# Check pods are running
kubectl get pods -n gpt-usage-limiter

# Check ingress
kubectl get ingress -n gpt-usage-limiter

# View logs
kubectl logs -n gpt-usage-limiter -l component=backend --tail=50
kubectl logs -n gpt-usage-limiter -l component=frontend --tail=50
```

## GitHub Actions Workflows

### ci-cd.yaml
Automatically builds and deploys on push to `main` or `develop` branches:
- Builds Docker images for backend and frontend
- Pushes to GitHub Container Registry
- Deploys to Kubernetes
- Runs security scans

### manual-deploy.yaml
Manual deployment workflow:
- Choose environment (production/staging/development)
- Specify image tag
- Deploy to Kubernetes

### setup-k8s.yaml
Initial setup workflow:
- Creates all Kubernetes resources
- Configures secrets from GitHub Secrets
- Deploys application

## Configuration Details

### ConfigMap (k8s/configmap.yaml)

Non-sensitive configuration:
- Backend host, port, database path
- JWT expiration time
- Admin username
- OpenAI API base URL
- Frontend API URL

### Secret (k8s/secret.yaml)

Sensitive configuration (use GitHub Secrets in production):
- JWT_SECRET: Secret key for signing JWTs
- ADMIN_PASSWORD: Admin user password

### PersistentVolumeClaim (k8s/pvc.yaml)

Storage for SQLite database:
- Default: 5Gi
- Access mode: ReadWriteOnce
- Mounted to `/app/data` in backend pods

### Ingress (k8s/ingress.yaml)

Routes traffic to services:
- `/` → Frontend
- `/api`, `/auth`, `/health` → Backend

Features:
- Automatic SSL with cert-manager
- Large header buffer sizes for auth cookies
- Request body size limit: 10MB
- Timeouts: 60s

## Scaling

### Horizontal Scaling

```bash
# Scale backend
kubectl scale deployment gpt-usage-limiter-backend --replicas=3 -n gpt-usage-limiter

# Scale frontend
kubectl scale deployment gpt-usage-limiter-frontend --replicas=3 -n gpt-usage-limiter
```

Or edit deployments:
```yaml
spec:
  replicas: 3
```

### Resource Limits

Current limits (per pod):
- Backend: 256Mi-512Mi RAM, 100m-500m CPU
- Frontend: 256Mi-512Mi RAM, 100m-500m CPU

Adjust in deployment files based on your needs.

## Troubleshooting

### Pods not starting

```bash
# Check pod status
kubectl describe pod <pod-name> -n gpt-usage-limiter

# Check logs
kubectl logs <pod-name> -n gpt-usage-limiter

# Check events
kubectl get events -n gpt-usage-limiter --sort-by='.lastTimestamp'
```

### Image pull errors

If using private registry:
```bash
# Create image pull secret
kubectl create secret docker-registry ghcr-secret \
  --docker-server=ghcr.io \
  --docker-username=YOUR_USERNAME \
  --docker-password=YOUR_GITHUB_TOKEN \
  --namespace=gpt-usage-limiter

# Uncomment imagePullSecrets in deployments
```

### Database issues

```bash
# Check PVC
kubectl get pvc -n gpt-usage-limiter

# Access backend pod to check database
kubectl exec -it <backend-pod-name> -n gpt-usage-limiter -- /bin/sh
ls -la /app/data/
```

### Ingress not working

```bash
# Check ingress controller logs
kubectl logs -n ingress-nginx -l app.kubernetes.io/component=controller

# Check cert-manager
kubectl get certificate -n gpt-usage-limiter
kubectl describe certificate gpt-usage-limiter-tls -n gpt-usage-limiter
```

## Monitoring

### Health Checks

Both deployments include liveness and readiness probes:
- Backend: `GET /health`
- Frontend: `GET /`

### Resource Monitoring

```bash
# Check resource usage
kubectl top pods -n gpt-usage-limiter
kubectl top nodes
```

## Backup and Restore

### Backup Database

```bash
# Copy database from pod
POD_NAME=$(kubectl get pod -n gpt-usage-limiter -l component=backend -o jsonpath='{.items[0].metadata.name}')
kubectl cp gpt-usage-limiter/$POD_NAME:/app/data/usage_data.db ./backup-$(date +%Y%m%d).db
```

### Restore Database

```bash
# Copy database to pod
kubectl cp ./backup.db gpt-usage-limiter/$POD_NAME:/app/data/usage_data.db

# Restart backend
kubectl rollout restart deployment/gpt-usage-limiter-backend -n gpt-usage-limiter
```

## Cleanup

```bash
# Delete all resources
kubectl delete namespace gpt-usage-limiter

# Or delete individually
kubectl delete -f k8s/
```

## Security Best Practices

1. **Secrets Management**: Use external secret management (e.g., sealed-secrets, external-secrets-operator)
2. **Network Policies**: Implement network policies to restrict pod-to-pod communication
3. **RBAC**: Create service accounts with minimal required permissions
4. **Image Scanning**: GitHub Actions workflow includes Trivy security scanning
5. **Regular Updates**: Keep dependencies and base images updated
6. **TLS**: Use cert-manager for automatic certificate management

## Production Checklist

- [ ] Update domain in ingress.yaml
- [ ] Set strong JWT_SECRET in GitHub Secrets
- [ ] Set strong ADMIN_PASSWORD in GitHub Secrets
- [ ] Configure proper storage class for PVC
- [ ] Set up monitoring (Prometheus/Grafana)
- [ ] Configure log aggregation (ELK/Loki)
- [ ] Set up backup strategy
- [ ] Configure resource limits based on load testing
- [ ] Enable pod autoscaling (HPA)
- [ ] Set up alerts for critical events
- [ ] Configure network policies
- [ ] Review and harden security settings

## Additional Resources

- [Kubernetes Documentation](https://kubernetes.io/docs/)
- [NGINX Ingress Controller](https://kubernetes.github.io/ingress-nginx/)
- [cert-manager](https://cert-manager.io/)
- [GitHub Container Registry](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry)
