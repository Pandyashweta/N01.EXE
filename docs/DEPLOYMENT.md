# N01 Web Platform — Deployment & Cost Transparency

## 1. Local Development (Zero-Cost)
Run locally with `docker compose up --build` (or run FastAPI + Vite directly):
- **AI Inference**: Local Ollama (`http://localhost:11434`, `qwen2.5-coder:3b`) — `$0`.
- **Database**: Local PostgreSQL container (or SQLite fallback) — `$0`.
- **Queue**: Local Redis container (or thread worker fallback) — `$0`.
- **Object Storage**: Local MinIO container (or local filesystem fallback) — `$0`.
- **Execution**: Local Docker Engine + Harbor 0.25.0 — `$0`.

## 2. Public Production Deployment (Paid Infrastructure Required)
Public multi-user hosting is **not free**. Deploying N01 publicly requires:
1. **Hosted AI Inference / GPU Compute**: Paid API provider (via `HostedOpenAICompatibleProvider`) or self-hosted GPU VMs for Ollama.
2. **Isolated Docker Execution Workers**: Dedicated Linux VMs or container sandboxes (e.g., AWS ECS/EC2, GCP Compute Engine, Fly.io) with strict CPU/RAM/network quotas.
3. **Managed PostgreSQL & Redis**: e.g., RDS/Cloud SQL + ElastiCache/Upstash.
4. **Managed Object Storage**: e.g., AWS S3, Cloudflare R2, or GCS.
5. **Frontend & API Hosting + TLS**: Reverse proxy / CDN with HTTPS and secret management.
