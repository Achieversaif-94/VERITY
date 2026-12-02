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

# Install system dependencies needed for Python
RUN apt-get update && apt-get install -y gcc && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY pyproject.toml README.md ./
COPY src/ ./src/
RUN pip install --no-cache-dir -e .

# Copy the built frontend from Stage 1
COPY --from=frontend /app/web/dist ./web/dist

# Copy benchmark tasks for the demo
COPY bench/ ./bench/

# Create directories for traces
RUN mkdir -p traces bench/runs

# Expose the default port
EXPOSE 8010

# Command to run the server
CMD ["verity", "serve", "--trace", "traces/live.jsonl", "--port", "8010"]