#!/usr/bin/env bash
#
# setup-tunnel.sh
# Cloudflare Tunnel setup script for Personal AI Platform
#
# This script:
#   1. Checks if cloudflared is installed
#   2. Logs in if not already authenticated
#   3. Creates the tunnel if it doesn't exist
#   4. Routes DNS records for all subdomains
#   5. Installs the systemd service
#   6. Starts the tunnel

set -euo pipefail

# ─── Configuration ───────────────────────────────────────────────────────────

TUNNEL_NAME="pap-ai-tunnel"
SERVICE_FILE="pap-ai-tunnel.service"
SYSTEMD_DIR="${HOME}/.config/systemd/user"
CLOUDFLARED_BIN="/opt/homebrew/bin/cloudflared"

# DNS routes: "<hostname>   <service-origin-url>"
# Add or remove lines as needed for your deployment.
# Note: Using .ai domain to match tunnel/config.yml
DNS_ROUTES=(
  "api.pap.ai         http://localhost:8000"
  "n8n.pap.ai         http://localhost:5678"
  "monitoring.pap.ai  http://localhost:3002"
  "langfuse.pap.ai    http://localhost:3001"
)

# Color helpers
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

info()  { echo -e "${GREEN}[INFO]${NC}  $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC}  $*"; }
error() { echo -e "${RED}[ERROR]${NC} $*"; }

# ─── Step 1: Check cloudflared ───────────────────────────────────────────────

step_check_cloudflared() {
  echo ""
  info "Step 1: Checking cloudflared installation..."

  if command -v cloudflared &>/dev/null; then
    info "cloudflared found: $(cloudflared --version)"
  elif [ -x "${CLOUDFLARED_BIN}" ]; then
    info "cloudflared found at ${CLOUDFLARED_BIN}: $("${CLOUDFLARED_BIN}" --version)"
  else
    error "cloudflared is not installed."
    echo "  Install it via Homebrew:"
    echo "    brew install cloudflared"
    echo "  Or download from: https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/"
    exit 1
  fi
}

# ─── Step 2: Authenticate ────────────────────────────────────────────────────

step_authenticate() {
  echo ""
  info "Step 2: Checking authentication..."

  # A quick way to test: try to list tunnels; if it fails, we need to log in.
  if "${CLOUDFLARED_BIN}" tunnel list &>/dev/null; then
    info "Already authenticated."
  else
    info "Not authenticated. Starting login..."
    "${CLOUDFLARED_BIN}" tunnel login
    echo ""
    if "${CLOUDFLARED_BIN}" tunnel list &>/dev/null; then
      info "Authentication successful."
    else
      error "Authentication failed. Please run 'cloudflared tunnel login' manually."
      exit 1
    fi
  fi
}

# ─── Step 3: Create tunnel ───────────────────────────────────────────────────

step_create_tunnel() {
  echo ""
  info "Step 3: Creating tunnel '${TUNNEL_NAME}' if it does not exist..."

  if "${CLOUDFLARED_BIN}" tunnel list | grep -q "${TUNNEL_NAME}"; then
    info "Tunnel '${TUNNEL_NAME}' already exists."
  else
    info "Creating tunnel '${TUNNEL_NAME}'..."
    "${CLOUDFLARED_BIN}" tunnel create "${TUNNEL_NAME}"
    info "Tunnel created."
  fi
}

# ─── Step 4: Route DNS ───────────────────────────────────────────────────────

step_route_dns() {
  echo ""
  info "Step 4: Routing DNS records..."

  for route in "${DNS_ROUTES[@]}"; do
    read -r hostname origin_url <<< "${route}"

    # Check if this hostname is already routed
    if "${CLOUDFLARED_BIN}" tunnel route dns "${TUNNEL_NAME}" "${hostname}" 2>&1 | grep -q "already exists"; then
      info "DNS route for '${hostname}' already exists."
    else
      info "Routing '${hostname}' -> ${origin_url} ..."
      "${CLOUDFLARED_BIN}" tunnel route dns "${TUNNEL_NAME}" "${hostname}"
      info "DNS route for '${hostname}' created."
    fi
  done
}

# ─── Step 5: Install systemd service ─────────────────────────────────────────

step_install_service() {
  echo ""
  info "Step 5: Installing systemd user service..."

  mkdir -p "${SYSTEMD_DIR}"
  cp "$(dirname "$0")/${SERVICE_FILE}" "${SYSTEMD_DIR}/"

  # Enable lingering for the user so the service starts on boot (even without login)
  loginctl enable-linger "${USER}" 2>/dev/null || true

  systemctl --user daemon-reload
  info "Systemd service installed at ${SYSTEMD_DIR}/${SERVICE_FILE}."
}

# ─── Step 6: Start the tunnel ────────────────────────────────────────────────

step_start_tunnel() {
  echo ""
  info "Step 6: Starting the tunnel..."

  systemctl --user enable "${SERVICE_FILE}"
  systemctl --user restart "${SERVICE_FILE}"

  # Small wait to check status
  sleep 2
  if systemctl --user is-active --quiet "${SERVICE_FILE}"; then
    info "Tunnel '${TUNNEL_NAME}' is now running."
  else
    warn "Tunnel may not have started. Check status with:"
    echo "  systemctl --user status ${SERVICE_FILE}"
  fi
}

# ─── Summary ─────────────────────────────────────────────────────────────────

print_summary() {
  echo ""
  echo "═══════════════════════════════════════════════════════════════════"
  info "Cloudflare Tunnel setup complete!"
  echo ""
  echo "  Tunnel name : ${TUNNEL_NAME}"
  echo "  Service     : ${SERVICE_FILE}"
  echo ""
  echo "  Useful commands:"
  echo "    Status           : systemctl --user status ${SERVICE_FILE}"
  echo "    Stop             : systemctl --user stop ${SERVICE_FILE}"
  echo "    Start            : systemctl --user start ${SERVICE_FILE}"
  echo "    Restart          : systemctl --user restart ${SERVICE_FILE}"
  echo "    Logs             : journalctl --user -u ${SERVICE_FILE} -f"
  echo "    List tunnels     : cloudflared tunnel list"
  echo "    Tunnel info      : cloudflared tunnel info ${TUNNEL_NAME}"
  echo "    Route help       : cloudflared tunnel route dns --help"
  echo "═══════════════════════════════════════════════════════════════════"
}

# ─── Main ────────────────────────────────────────────────────────────────────

main() {
  echo ""
  echo "═══════════════════════════════════════════════════════════════════"
  echo "  Cloudflare Tunnel Setup — Personal AI Platform"
  echo "═══════════════════════════════════════════════════════════════════"

  step_check_cloudflared
  step_authenticate
  step_create_tunnel
  step_route_dns
  step_install_service
  step_start_tunnel
  print_summary
}

main "$@"
