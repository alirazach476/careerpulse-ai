# Web image. Build from the repository root:  docker build -f infrastructure/docker/web/Dockerfile -t careerpulse-web .
# API_URL is where this site forwards /api/* requests; it is fixed at build time (Next.js writes it into its routes).
FROM node:22-alpine AS build
WORKDIR /web
COPY apps/frontend/package.json apps/frontend/package-lock.json apps/frontend/.npmrc ./
RUN npm ci
COPY apps/frontend ./
ARG API_URL=http://api:8000
ENV API_URL=$API_URL NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM node:22-alpine
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
WORKDIR /web
RUN addgroup -S app && adduser -S app -G app
COPY --from=build --chown=app /web/.next/standalone ./
COPY --from=build --chown=app /web/.next/static ./.next/static
COPY --from=build --chown=app /web/public ./public
USER app
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD wget -qO- http://127.0.0.1:3000/ >/dev/null || exit 1
CMD ["node", "server.js"]
