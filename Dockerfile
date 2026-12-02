# Stage 1: Build the React frontend
FROM node:20-alpine AS frontend
WORKDIR /app/web
COPY web/package*.json ./
RUN npm install
COPY web/ .
RUN npm run build

# Stage 2: Python Backend + Serve Frontend
FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y gcc && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml README.md ./
COPY src/ ./src/
RUN pip install --no-cache-dir -e .
COPY --from=frontend /app/web/dist ./web/dist
COPY bench/ ./bench/
RUN mkdir -p traces bench/runs
EXPOSE 8010
CMD ["verity", "serve", "--trace", "traces/live.jsonl", "--port", "8010"]
