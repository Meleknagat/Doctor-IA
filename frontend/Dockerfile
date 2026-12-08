# MEDVERSE web — Next.js standalone server
FROM node:24-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

FROM node:24-alpine AS build
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1
# /api rewrites are resolved at build time, so the API address is a build argument
ARG BACKEND_URL=http://api:8000
ENV BACKEND_URL=$BACKEND_URL
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

FROM node:24-alpine AS run
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
RUN adduser -D -u 10001 medverse
COPY --from=build --chown=medverse /app/.next/standalone ./
COPY --from=build --chown=medverse /app/.next/static ./.next/static
COPY --from=build --chown=medverse /app/public ./public
USER medverse
EXPOSE 3000
HEALTHCHECK --interval=20s --timeout=4s --retries=5 CMD wget -qO- http://127.0.0.1:3000/ >/dev/null || exit 1
CMD ["node", "server.js"]
