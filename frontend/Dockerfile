FROM node:22.22.0-slim
WORKDIR /app
RUN npm install -g pnpm@11.25.0
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY frontend/package.json ./frontend/package.json
RUN pnpm install --frozen-lockfile
COPY frontend/ ./frontend/
RUN pnpm --filter frontend build
EXPOSE 5173
CMD ["pnpm", "--filter", "frontend", "preview"]
