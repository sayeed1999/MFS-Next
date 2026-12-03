# syntax=docker/dockerfile:1
FROM docker.io/library/golang:1.25-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -trimpath -ldflags="-s -w" -o /out/mfs .

FROM docker.io/library/alpine:3.21
RUN addgroup -S -g 10001 app && adduser -S -u 10001 -G app app \
    && mkdir /data && chown app:app /data
COPY --from=build /out/mfs /usr/local/bin/mfs
# Migrate, seed only when the ledger is empty (SeedIfEmpty is idempotent), then serve.
RUN printf '#!/bin/sh\nset -e\nmfs migrate\nmfs seed\nexec mfs serve\n' > /usr/local/bin/entrypoint.sh \
    && chmod +x /usr/local/bin/entrypoint.sh
USER app
ENV DATABASE_URL=file:/data/mfs.db SEED_MODE=demo PORT=8080 LOG_LEVEL=info
VOLUME /data
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=5 \
    CMD wget -q -O /dev/null "http://127.0.0.1:${PORT}/health" || exit 1
ENTRYPOINT ["entrypoint.sh"]
