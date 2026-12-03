FROM node:22-bookworm-slim

RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*
RUN corepack enable && corepack prepare pnpm@10.12.1 --activate

WORKDIR /app
RUN git clone https://github.com/colinhacks/zod.git /app && git checkout e8e206fa33ac5fe7ce20a2beb12d57b1cb3df653
RUN pnpm install --frozen-lockfile
