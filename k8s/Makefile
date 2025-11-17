# Kubernetes Deployment Makefile

NAMESPACE := gpt-usage-limiter
KUBECTL := kubectl

.PHONY: help
help: ## Show this help message
	@echo 'Usage: make [target]'
	@echo ''
	@echo 'Available targets:'
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  %-20s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

.PHONY: deploy
deploy: ## Deploy all resources to Kubernetes
	$(KUBECTL) apply -f namespace.yaml
	$(KUBECTL) apply -f configmap.yaml
	$(KUBECTL) apply -f secret.yaml
	$(KUBECTL) apply -f pvc.yaml
	$(KUBECTL) apply -f backend-deployment.yaml
	$(KUBECTL) apply -f backend-service.yaml
	$(KUBECTL) apply -f frontend-deployment.yaml
	$(KUBECTL) apply -f frontend-service.yaml
	$(KUBECTL) apply -f ingress.yaml
	@echo "Waiting for deployments to be ready..."
	$(KUBECTL) wait --for=condition=available --timeout=300s deployment/gpt-usage-limiter-backend -n $(NAMESPACE)
	$(KUBECTL) wait --for=condition=available --timeout=300s deployment/gpt-usage-limiter-frontend -n $(NAMESPACE)

.PHONY: deploy-kustomize
deploy-kustomize: ## Deploy using kustomize
	$(KUBECTL) apply -k .

.PHONY: delete
delete: ## Delete all resources from Kubernetes
	$(KUBECTL) delete -f ingress.yaml --ignore-not-found=true
	$(KUBECTL) delete -f frontend-service.yaml --ignore-not-found=true
	$(KUBECTL) delete -f frontend-deployment.yaml --ignore-not-found=true
	$(KUBECTL) delete -f backend-service.yaml --ignore-not-found=true
	$(KUBECTL) delete -f backend-deployment.yaml --ignore-not-found=true
	$(KUBECTL) delete -f pvc.yaml --ignore-not-found=true
	$(KUBECTL) delete -f secret.yaml --ignore-not-found=true
	$(KUBECTL) delete -f configmap.yaml --ignore-not-found=true
	$(KUBECTL) delete -f namespace.yaml --ignore-not-found=true

.PHONY: status
status: ## Show status of all resources
	@echo "=== Namespace ==="
	$(KUBECTL) get namespace $(NAMESPACE)
	@echo ""
	@echo "=== Deployments ==="
	$(KUBECTL) get deployments -n $(NAMESPACE)
	@echo ""
	@echo "=== Pods ==="
	$(KUBECTL) get pods -n $(NAMESPACE)
	@echo ""
	@echo "=== Services ==="
	$(KUBECTL) get services -n $(NAMESPACE)
	@echo ""
	@echo "=== Ingress ==="
	$(KUBECTL) get ingress -n $(NAMESPACE)
	@echo ""
	@echo "=== PVC ==="
	$(KUBECTL) get pvc -n $(NAMESPACE)

.PHONY: logs-backend
logs-backend: ## Show backend logs
	$(KUBECTL) logs -n $(NAMESPACE) -l component=backend --tail=100 -f

.PHONY: logs-frontend
logs-frontend: ## Show frontend logs
	$(KUBECTL) logs -n $(NAMESPACE) -l component=frontend --tail=100 -f

.PHONY: describe-backend
describe-backend: ## Describe backend deployment
	$(KUBECTL) describe deployment gpt-usage-limiter-backend -n $(NAMESPACE)

.PHONY: describe-frontend
describe-frontend: ## Describe frontend deployment
	$(KUBECTL) describe deployment gpt-usage-limiter-frontend -n $(NAMESPACE)

.PHONY: restart-backend
restart-backend: ## Restart backend deployment
	$(KUBECTL) rollout restart deployment/gpt-usage-limiter-backend -n $(NAMESPACE)
	$(KUBECTL) rollout status deployment/gpt-usage-limiter-backend -n $(NAMESPACE)

.PHONY: restart-frontend
restart-frontend: ## Restart frontend deployment
	$(KUBECTL) rollout restart deployment/gpt-usage-limiter-frontend -n $(NAMESPACE)
	$(KUBECTL) rollout status deployment/gpt-usage-limiter-frontend -n $(NAMESPACE)

.PHONY: scale-backend
scale-backend: ## Scale backend (usage: make scale-backend REPLICAS=3)
	@if [ -z "$(REPLICAS)" ]; then echo "Error: REPLICAS not set. Usage: make scale-backend REPLICAS=3"; exit 1; fi
	$(KUBECTL) scale deployment/gpt-usage-limiter-backend --replicas=$(REPLICAS) -n $(NAMESPACE)

.PHONY: scale-frontend
scale-frontend: ## Scale frontend (usage: make scale-frontend REPLICAS=3)
	@if [ -z "$(REPLICAS)" ]; then echo "Error: REPLICAS not set. Usage: make scale-frontend REPLICAS=3"; exit 1; fi
	$(KUBECTL) scale deployment/gpt-usage-limiter-frontend --replicas=$(REPLICAS) -n $(NAMESPACE)

.PHONY: exec-backend
exec-backend: ## Execute shell in backend pod
	$(KUBECTL) exec -it -n $(NAMESPACE) $$($(KUBECTL) get pod -n $(NAMESPACE) -l component=backend -o jsonpath='{.items[0].metadata.name}') -- /bin/sh

.PHONY: exec-frontend
exec-frontend: ## Execute shell in frontend pod
	$(KUBECTL) exec -it -n $(NAMESPACE) $$($(KUBECTL) get pod -n $(NAMESPACE) -l component=frontend -o jsonpath='{.items[0].metadata.name}') -- /bin/sh

.PHONY: backup-db
backup-db: ## Backup database from backend pod
	@mkdir -p backups
	$(KUBECTL) cp $(NAMESPACE)/$$($(KUBECTL) get pod -n $(NAMESPACE) -l component=backend -o jsonpath='{.items[0].metadata.name}'):/app/data/usage_data.db ./backups/backup-$$(date +%Y%m%d-%H%M%S).db
	@echo "Database backed up to backups/backup-$$(date +%Y%m%d-%H%M%S).db"

.PHONY: restore-db
restore-db: ## Restore database to backend pod (usage: make restore-db DB_FILE=backup.db)
	@if [ -z "$(DB_FILE)" ]; then echo "Error: DB_FILE not set. Usage: make restore-db DB_FILE=backup.db"; exit 1; fi
	@if [ ! -f "$(DB_FILE)" ]; then echo "Error: File $(DB_FILE) not found"; exit 1; fi
	$(KUBECTL) cp $(DB_FILE) $(NAMESPACE)/$$($(KUBECTL) get pod -n $(NAMESPACE) -l component=backend -o jsonpath='{.items[0].metadata.name}'):/app/data/usage_data.db
	@echo "Database restored. Restarting backend..."
	$(KUBECTL) rollout restart deployment/gpt-usage-limiter-backend -n $(NAMESPACE)

.PHONY: events
events: ## Show recent events in namespace
	$(KUBECTL) get events -n $(NAMESPACE) --sort-by='.lastTimestamp'

.PHONY: top
top: ## Show resource usage
	$(KUBECTL) top pods -n $(NAMESPACE)

.PHONY: port-forward-backend
port-forward-backend: ## Port forward backend service to localhost:8000
	$(KUBECTL) port-forward -n $(NAMESPACE) service/gpt-usage-limiter-backend 8000:8000

.PHONY: port-forward-frontend
port-forward-frontend: ## Port forward frontend service to localhost:3000
	$(KUBECTL) port-forward -n $(NAMESPACE) service/gpt-usage-limiter-frontend 3000:80
