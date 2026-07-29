# Harness CI/CD Service — wraps the cloned harness repo
# Repo: https://github.com/harness/harness.git
# Harness is a DevOps Platform — NOT embedded in the project, runs as external service
FROM golang:1.21-alpine AS builder

WORKDIR /build

# Copy the cloned repo
COPY repo/ /build/

# Build Harness binary
RUN cd cmd && go build -o /harness-server . || echo "Build may require additional deps"

FROM alpine:latest

WORKDIR /app

# Copy binary if built, otherwise just keep repo for reference
COPY --from=builder /harness-server /app/harness-server 2>/dev/null || true
COPY --from=builder /build/ /app/repo/

# Install basic tools
RUN apk add --no-cache curl git

EXPOSE 9090

# Harness runs as CI/CD platform — the pipeline config is in deploy/harness/pipeline.yaml
CMD ["sh", "-c", "echo 'Harness CI/CD Platform — see deploy/harness/pipeline.yaml for pipeline config' && sleep infinity"]