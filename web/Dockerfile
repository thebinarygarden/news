FROM node:24-alpine AS base
WORKDIR /app
# pnpm version comes from the packageManager field in package.json
RUN corepack enable

# Build the page
FROM base AS builder
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile
COPY . .
RUN pnpm build

# Only what the server needs at runtime
FROM base AS deps
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile --prod

FROM node:24-alpine AS runner
WORKDIR /app

ENV NODE_ENV=production
ENV PORT=8080

COPY --from=deps /app/node_modules ./node_modules
COPY --from=builder /app/dist ./dist
# Node runs the server's TypeScript as it is, so there is no server build.
COPY package.json ./
COPY server ./server
COPY shared ./shared

USER node

EXPOSE 8080

CMD ["node", "server/server.ts"]
