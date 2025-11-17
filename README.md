# NAM - Neural Adaptive Motor

Sistema de inteligencia artificial autónomo diseñado para evolucionar, auto-optimizarse y rediseñarse a través de ciclos iterativos continuos.

## Descripción

NAM (Neural Adaptive Motor) es un sistema de IA autónomo que implementa:

- **Motor de Decisión MDP/CMDP** con Soft Actor-Critic (SAC)
- **Bandits Híbridos** (Thompson Sampling + LinUCB) para exploración-explotación
- **Detección de Drift** proactiva con múltiples tests estadísticos
- **Bitácora Inmutable** con hash chain para trazabilidad completa
- **Orquestación con n8n** para workflows visuales
- **Observabilidad** con Prometheus y Grafana

## Arquitectura

```
┌─────────────────────────────────────────────────────────┐
│                     n8n Workflows                        │
│              (Orquestación Principal)                    │
└──────────────┬──────────────────────────┬───────────────┘
               │                          │
    ┌──────────▼──────────┐    ┌─────────▼──────────┐
    │  Decision Engine    │    │  Metrics System    │
    │  - SAC (MDP/CMDP)  │    │  - Drift Detection │
    │  - Thompson/LinUCB  │    │  - SLO Management  │
    └──────────┬──────────┘    └─────────┬──────────┘
               │                          │
               └──────────┬───────────────┘
                          │
                ┌─────────▼──────────┐
                │   Redis Streams    │
                │ (Event Bus)        │
                └─────────┬──────────┘
                          │
          ┌───────────────┼───────────────┐
          │               │               │
    ┌─────▼─────┐  ┌─────▼──────┐  ┌────▼────┐
    │ Immutable │  │  Feature   │  │ Postgres│
    │   Log     │  │   Store    │  │  (FS)   │
    └───────────┘  └────────────┘  └─────────┘
```

## Estructura del Proyecto

```
.
├── n8n-workflows/          # Workflows de n8n en formato JSON
│   └── NAM_Orchestrator_Main.json
├── src/nam/                # Código fuente Python
│   ├── decision/           # Motor de decisión (MDP/CMDP + Bandits)
│   │   └── decision_engine.py
│   ├── metrics/            # Sistema de métricas y drift
│   │   └── drift_detection.py
│   ├── log/                # Bitácora inmutable
│   │   └── immutable_log.py
│   ├── coherence/          # Agente de coherencia
│   └── hypothesis/         # Motor de hipótesis
├── config/                 # Configuraciones
│   └── nam_config.json
├── docs/                   # Documentación técnica
├── docker-compose.yml      # Stack completo Docker
├── Dockerfile             # Imagen NAM
└── requirements.txt        # Dependencias Python
```

## Instalación

### Requisitos Previos

- Docker y Docker Compose
- Python 3.11+
- Redis
- PostgreSQL (opcional, incluido en docker-compose)

### Instalación Rápida con Docker

```bash
# Clonar el repositorio
git clone https://github.com/tu-usuario/Entrgo-spain.git
cd Entrgo-spain

# Iniciar todos los servicios
docker-compose up -d

# Verificar que todo está funcionando
docker-compose ps
```

Los servicios estarán disponibles en:
- **n8n**: http://localhost:5678 (admin/changeme)
- **Grafana**: http://localhost:3000 (admin/changeme)
- **Prometheus**: http://localhost:9090
- **Redis**: localhost:6379
- **PostgreSQL**: localhost:5432

### Instalación Manual (Desarrollo)

```bash
# Crear entorno virtual
python3 -m venv venv
source venv/bin/activate  # En Windows: venv\Scripts\activate

# Instalar dependencias
pip install -r requirements.txt

# Iniciar Redis (en otra terminal)
redis-server

# Configurar variables de entorno
export NAM_CONFIG_PATH=./config/nam_config.json

# Ejecutar motor de decisión
python3 src/nam/decision/decision_engine.py evaluate --state '{...}'
```

## Uso

### 1. Importar Workflows en n8n

1. Accede a n8n en http://localhost:5678
2. Importa el workflow: `n8n-workflows/NAM_Orchestrator_Main.json`
3. Activa el workflow

### 2. Ejecutar Ciclo de Decisión

#### Vía Webhook (desde n8n)

```bash
curl -X POST http://localhost:5678/webhook/nam/cycle/start \
  -H "Content-Type: application/json" \
  -d '{
    "state": {
      "metrics": {
        "latency_p95": 150.5,
        "throughput_rps": 1200,
        "error_rate": 0.001
      },
      "configuration": {},
      "context": {
        "timestamp": 1234567890
      },
      "timestamp": 1234567890
    },
    "sample_count": 50
  }'
```

#### Vía CLI (Motor de Decisión)

```bash
# Evaluar estado
python3 src/nam/decision/decision_engine.py evaluate \
  --state '{"metrics": {"latency": 100}, "configuration": {}, "context": {}, "timestamp": 0}'

# Tomar decisión
python3 src/nam/decision/decision_engine.py decide \
  --context '{"cpu": 0.6, "memory": 0.5, "timestamp": 0}'
```

### 3. Detección de Drift

```bash
# Verificar drift en métricas actuales
python3 src/nam/metrics/drift_detection.py check \
  --metrics '{"latency_p95": [150, 160, 155, 170, 180]}'

# Establecer baseline
python3 src/nam/metrics/drift_detection.py set_baseline \
  --metric-name latency_p95 \
  --baseline-data '[100, 105, 102, 98, 103]'

# Ver estadísticas
python3 src/nam/metrics/drift_detection.py status
```

### 4. Bitácora Inmutable

```bash
# Añadir entrada
python3 src/nam/log/immutable_log.py append \
  --type decision \
  --entry '{"action": "scale_up", "confidence": 0.85}'

# Verificar integridad
python3 src/nam/log/immutable_log.py verify

# Consultar entradas
python3 src/nam/log/immutable_log.py query \
  --type decision \
  --limit 10

# Ver estadísticas
python3 src/nam/log/immutable_log.py stats

# Exportar audit trail
python3 src/nam/log/immutable_log.py export \
  --output audit_trail.json
```

## Componentes Principales

### Motor de Decisión

Implementa:
- **MDP/CMDP** para decisiones secuenciales bajo restricciones
- **Thompson Sampling** para exploración inicial (cold-start)
- **LinUCB** para explotación contextual
- **Umbrales probabilísticos**:
  - p ≥ 0.70: Aplicación autónoma
  - 0.55 ≤ p < 0.70: Revisión humana
  - p < 0.55: Descarte

**Ubicación**: `src/nam/decision/decision_engine.py`

### Sistema de Detección de Drift

Detección proactiva con múltiples tests:
- **Kolmogorov-Smirnov Test**
- **Chi-Square Test**
- **Maximum Mean Discrepancy (MMD)**
- **Wasserstein Distance**

Usa **consensus voting** para decisiones robustas.

**Severidades**:
- **Low (0.1)**: Log y monitoreo
- **Medium (0.3)**: Alerta y preparar reentrenamiento
- **High (0.5)**: Reentrenamiento inmediato + fallback
- **Critical (0.7)**: Rollback de emergencia

**Ubicación**: `src/nam/metrics/drift_detection.py`

### Bitácora Inmutable

Registro con integridad criptográfica:
- **Hash Chain**: Cada entrada incluye hash de la anterior
- **Verificación**: Detección de modificaciones
- **Trazabilidad**: Auditoría completa
- **Export**: Cumplimiento regulatorio

**Ubicación**: `src/nam/log/immutable_log.py`

## Configuración

### Archivo Principal: `config/nam_config.json`

```json
{
  "decision_engine": {
    "thresholds": {
      "autonomous": 0.70,
      "review": 0.55
    }
  },
  "drift_detection": {
    "consensus_threshold": 0.5,
    "baseline_window": 10000
  },
  "slo": {
    "availability_target": 0.999,
    "latency_p95_ms": 200
  }
}
```

### Variables de Entorno

```bash
NAM_CONFIG_PATH=/config/nam_config.json
REDIS_HOST=localhost
REDIS_PORT=6379
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
```

## Monitoreo

### Métricas Principales

El sistema expone métricas en formato Prometheus:

- **nam_decisions_total**: Total de decisiones tomadas
- **nam_decisions_confidence**: Distribución de confianza
- **nam_drift_detected_total**: Detecciones de drift
- **nam_bandit_phase**: Fase actual (exploration/exploitation)
- **nam_sample_count**: Número de muestras acumuladas

### Dashboards Grafana

Importa los dashboards desde: `config/grafana/dashboards/`

- **Operational Dashboard**: Métricas en tiempo real
- **Drift Dashboard**: Detección y análisis de drift
- **Decision Dashboard**: Análisis de decisiones

## Fase de Desarrollo

### ✅ Fase 1 - Foundation (Actual)

- [x] Modular Monolith con event-driven architecture
- [x] SAC con restricciones Lagrangianas (Stable-Baselines3)
- [x] Thompson Sampling para cold-start
- [x] LinUCB para explotación contextual
- [x] Feature Store básico con Redis
- [x] Detección de drift multi-método
- [x] Bitácora inmutable con hash chain
- [x] Orquestación con n8n
- [x] Monitoreo con Prometheus/Grafana

### 🔄 Fase 2 - Optimización (3-6 meses)

- [ ] CVaR optimization con CVXPy
- [ ] Optimización de umbrales mediante ROC analysis
- [ ] Pipeline de A/B testing
- [ ] Feature Store offline con PostgreSQL/TimescaleDB
- [ ] Explicabilidad con SHAP/LIME

### 📋 Fase 3 - Producción (6-9 meses)

- [ ] Migración selectiva a microservicios
- [ ] Istio service mesh
- [ ] Ray RLlib para training distribuido
- [ ] Chaos engineering
- [ ] Auto-scaling avanzado

## Documentación Técnica

### Documentos Base

- **FASE1_v3_GOLD_COMPLETA.md**: Especificaciones técnicas completas
- **STACK_TECNOLOGICO_VALIDADO.md**: Stack tecnológico validado
- **RECOMENDACIONES_IMPLEMENTACION.md**: Guía de implementación por fases

### Principios Fundacionales

1. **Bitácora Inmutable**: Trazabilidad completa
2. **Modularidad Estricta**: Separación de responsabilidades
3. **Política INTERNAL_FIRST**: Priorizar recursos internos
4. **Optimización Coste-Latencia**: Balance eficiencia/rendimiento
5. **Umbrales Probabilísticos**: Autonomía adaptativa

## Testing

```bash
# Instalar dependencias de desarrollo
pip install -r requirements.txt

# Ejecutar tests
pytest tests/ -v --cov=src/nam

# Ejecutar tests específicos
pytest tests/test_decision_engine.py -v

# Linting
black src/
flake8 src/
mypy src/
```

## Troubleshooting

### Redis no conecta

```bash
# Verificar que Redis está corriendo
docker-compose ps redis

# Ver logs
docker-compose logs redis

# Reiniciar Redis
docker-compose restart redis
```

### n8n no carga workflows

```bash
# Verificar permisos de archivos
ls -la n8n-workflows/

# Copiar manualmente
docker cp n8n-workflows/NAM_Orchestrator_Main.json nam-n8n:/home/node/.n8n/
```

### Errores de drift detection

```bash
# Verificar baseline establecido
python3 src/nam/metrics/drift_detection.py status

# Resetear baseline
redis-cli DEL nam:baseline:*
```

## Contribuir

1. Fork el proyecto
2. Crea tu feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit tus cambios (`git commit -m 'Add some AmazingFeature'`)
4. Push a la rama (`git push origin feature/AmazingFeature`)
5. Abre un Pull Request

## Licencia

Este proyecto está bajo licencia MIT. Ver `LICENSE` para más detalles.

## Contacto

NAM Team - [tu-email@example.com]

Project Link: [https://github.com/tu-usuario/Entrgo-spain](https://github.com/tu-usuario/Entrgo-spain)

## Agradecimientos

- Basado en especificaciones técnicas NAM v3 GOLD
- Stack tecnológico validado industrialmente
- Inspirado en sistemas de Uber Michelangelo y Netflix Recommendations

---

**Nota**: Este sistema está en desarrollo activo. La Fase 1 está completa, pero se recomienda revisar la documentación técnica completa antes de desplegar en producción.
