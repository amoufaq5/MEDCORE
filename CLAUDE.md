# MedCore AI - Session Memory

## Architecture Overview

MedCore AI is a multi-component medical AI platform with the following structure:

- **backend/** - FastAPI Python backend (REST + WebSocket API)
- **frontend/** - Next.js React web dashboard
- **mobile/** - React Native (Expo) mobile app
- **training/** - ML training pipelines (LoRA fine-tuning, DeBERTa router)
- **shared/** - Shared types, constants, and utilities
- **config/** - Configuration files

### Data Stores
- **PostgreSQL 16** - Structured data (users, sessions, audit logs)
- **MongoDB 7.0** - Unstructured clinical documents, FHIR resources
- **Redis 7.2** - Caching, session store, pub/sub

### ML Models
- Base: Mixtral-8x7B-v0.1 (46.7B params, sparse MoE) — full fine-tuning
- Router: DeBERTa-v3-base for intent classification / specialty routing
- Training: DeepSpeed ZeRO Stage 3 on 8x A100 80GB, 2-3M examples
- Inference: Local or RunPod serverless

## Architecture Decisions

- HIPAA-first design: all PHI encrypted at rest (pgcrypto) and in transit
- FHIR R4 compliant data model for interoperability
- Hybrid DB: Postgres for relational + Mongo for documents
- Full fine-tuning of Mixtral-8x7B with DeepSpeed ZeRO-3 for maximum quality
- DeBERTa router to classify queries before dispatching to specialist adapters
- Docker Compose for local dev; Kubernetes planned for production

## Phase Status

- [x] Phase 0: Project scaffolding and environment setup
- [ ] Phase 1: Backend API foundation (FastAPI, auth, DB schemas)
- [ ] Phase 2: ML pipeline (data prep, LoRA training, router training)
- [ ] Phase 3: Frontend dashboard (Next.js)
- [ ] Phase 4: Mobile app (React Native / Expo)
- [ ] Phase 5: Integration, testing, and deployment

## Key File Locations

| Purpose               | Path                                  |
|----------------------|---------------------------------------|
| Environment config    | `.env`, `.env.example`               |
| Docker dev services   | `docker-compose.dev.yml`             |
| Makefile targets      | `Makefile`                           |
| DB init script        | `backend/sql/init.sql`               |
| Backend entrypoint    | `backend/`                           |
| Frontend entrypoint   | `frontend/`                          |
| Mobile entrypoint     | `mobile/`                            |
| Training pipelines    | `training/`                          |
| Shared utilities      | `shared/`                            |

## Commands

```bash
make bootstrap    # Full local setup (venv, deps, docker services)
make dev          # Start Postgres, Mongo, Redis containers
make test         # Run backend + frontend tests
make lint         # Run ruff, mypy, eslint
make train-setup  # Prepare training env, check GPU, create dirs
make clean        # Tear down containers, remove caches and artifacts
```

## Notes

- `.env` is gitignored; use `.env.example` as the template
- Secrets (APP_SECRET_KEY, JWT_SECRET, PHI_ENCRYPTION_KEY) are auto-generated during bootstrap
- PostgreSQL init script enables uuid-ossp and pgcrypto extensions
