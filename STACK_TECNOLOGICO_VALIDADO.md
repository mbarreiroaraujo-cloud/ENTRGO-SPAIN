# Stack Tecnológico NAM - Validado por Investigación

## Core Components

### Reinforcement Learning
- **Desarrollo**: Stable-Baselines3
- **Producción**: Ray RLlib
- **Algoritmo Principal**: SAC (Soft Actor-Critic) con restricciones Lagrangianas

### Multi-Armed Bandits
- **Algoritmos**: Thompson Sampling + LinUCB (híbrido)
- **Librería**: contextualbandits (desarrollo)
- **Producción**: vowpalwabbit

### Orquestación
- **Workflows**: n8n (visual)
- **Eventos**: Redis Streams (alta frecuencia)
- **Procesos Críticos**: Temporal

### Observabilidad
- **Métricas**: Prometheus
- **Visualización**: Grafana
- **Tracing**: Jaeger
- **Logs**: ELK Stack (opcional)

### Data Layer
- **Feature Store Online**: Redis (<1ms latency)
- **Feature Store Offline**: PostgreSQL
- **Time Series**: TimescaleDB (opcional)

### Service Mesh & Resiliencia
- **Service Mesh**: Istio con Envoy proxies
- **Circuit Breaker**: Istio nativo
- **Rate Limiting**: Envoy filters
- **Load Balancing**: Envoy upstream

### Optimización Matemática
- **CVaR**: CVXPy
- **Optimización Convexa**: CVXOPT
- **Análisis ROC**: scikit-learn

### Explicabilidad
- **Local**: LIME
- **Global**: SHAP
- **Feature Importance**: Built-in en modelos

## Evolución Recomendada

### MVP (Mes 1)
- n8n + Redis + PostgreSQL
- Stable-Baselines3
- Prometheus + Grafana básico

### Beta (Mes 3)
- Añadir contextualbandits
- Feature Store completo
- Monitoreo avanzado

### Producción (Mes 6)
- Migrar a Ray RLlib
- Implementar Istio
- Explicabilidad completa

## Validación Industrial
- Similar a Uber Michelangelo
- Comparable con Netflix Recommendations
- Alineado con Google best practices