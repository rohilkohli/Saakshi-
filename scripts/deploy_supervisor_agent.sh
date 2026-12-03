#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: deploy_supervisor_agent.sh --probe on|off [--dry-run] [--engine-id ID] [--yes-new]

Without --engine-id, creating a new Agent Runtime resource requires --yes-new.
EOF
}

fail() {
  printf 'ERROR: %s\n' "$1" >&2
  exit 2
}

probe=""
engine_id=""
dry_run=0
yes_new=0

while (($#)); do
  case "$1" in
    --probe)
      (($# >= 2)) || fail "--probe requires on or off."
      probe="$2"
      shift 2
      ;;
    --engine-id)
      (($# >= 2)) || fail "--engine-id requires an id."
      engine_id="$2"
      shift 2
      ;;
    --dry-run)
      dry_run=1
      shift
      ;;
    --yes-new)
      yes_new=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      fail "Unknown option: $1"
      ;;
  esac
done

[[ "$probe" == "on" || "$probe" == "off" ]] || fail "--probe on|off is required."

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd -- "$script_dir/.." && pwd)"
env_file="${SAAKSHI_AGENT_ENV_FILE:-$repo_root/supervisor_agent/.env}"
[[ -f "$env_file" ]] || fail "Environment file not found: supervisor_agent/.env."

project=""
location=""
server_url=""
supervisor_key=""
while IFS= read -r line || [[ -n "$line" ]]; do
  trimmed="${line#"${line%%[![:space:]]*}"}"
  [[ -z "$trimmed" || "$trimmed" == \#* ]] && continue
  [[ "$line" =~ ^[[:space:]]*([A-Za-z_][A-Za-z0-9_]*)[[:space:]]*=(.*)$ ]] ||
    fail "Invalid line in supervisor_agent/.env."

  name="${BASH_REMATCH[1]}"
  value="${BASH_REMATCH[2]}"
  value="${value#"${value%%[![:space:]]*}"}"
  value="${value%"${value##*[![:space:]]}"}"
  if [[ ${#value} -ge 2 && ( "$value" == \"*\" || "$value" == \'*\' ) ]]; then
    value="${value:1:${#value}-2}"
  fi

  case "$name" in
    GOOGLE_CLOUD_PROJECT) project="$value" ;;
    GOOGLE_CLOUD_LOCATION) location="$value" ;;
    SAAKSHI_SERVER_URL) server_url="$value" ;;
    SAAKSHI_SUPERVISOR_KEY) supervisor_key="$value" ;;
  esac
done < "$env_file"

[[ -n "$project" ]] || fail "GOOGLE_CLOUD_PROJECT must be set in supervisor_agent/.env."
[[ -n "$location" ]] || fail "GOOGLE_CLOUD_LOCATION must be set in supervisor_agent/.env."
[[ "$server_url" =~ ^https://[^/[:space:]]+(/.*)?$ ]] ||
  fail "SAAKSHI_SERVER_URL must be an HTTPS URL in supervisor_agent/.env."

key_lower="$(printf '%s' "$supervisor_key" | tr '[:upper:]' '[:lower:]')"
[[ -n "$supervisor_key" ]] || fail "SAAKSHI_SUPERVISOR_KEY must be set in supervisor_agent/.env."
case "$key_lower" in
  replace-with-a-long-random-string|your-supervisor-key|placeholder|changeme|change-me)
    fail "SAAKSHI_SUPERVISOR_KEY must not be a placeholder."
    ;;
esac

if [[ -z "$engine_id" ]]; then
  printf 'WARNING: no --engine-id provided; this creates a new Agent Runtime resource and uses the daily creation quota.\n' >&2
  ((yes_new == 1)) || fail "Pass --yes-new to confirm creating a new resource."
fi

umask 077
deploy_root="$(mktemp -d "${TMPDIR:-/tmp}/saakshi-agent-deploy.XXXXXX")" ||
  fail "Could not create a temporary deployment directory."
trap 'rm -rf -- "$deploy_root"' EXIT
deploy_agent_dir="$deploy_root/supervisor_agent"
mkdir "$deploy_agent_dir"
cp -R "$repo_root/supervisor_agent/." "$deploy_agent_dir/"
rm -f -- "$deploy_agent_dir/.env"
: > "$deploy_agent_dir/.env"

probe_written=0
while IFS= read -r line || [[ -n "$line" ]]; do
  if [[ "$line" =~ ^[[:space:]]*SAAKSHI_PROBE[[:space:]]*= ]]; then
    if ((probe_written == 0)); then
      printf 'SAAKSHI_PROBE=%s\n' "$probe" >> "$deploy_agent_dir/.env"
      probe_written=1
    fi
  else
    printf '%s\n' "$line" >> "$deploy_agent_dir/.env"
  fi
done < "$env_file"
if ((probe_written == 0)); then
  printf 'SAAKSHI_PROBE=%s\n' "$probe" >> "$deploy_agent_dir/.env"
fi

command_args=(
  adk deploy agent_engine
  "--project=$project"
  "--region=$location"
  "--display_name=Saakshi supervisor"
)
if [[ -n "$engine_id" ]]; then
  command_args+=("--agent_engine_id=$engine_id")
fi
command_args+=("$deploy_agent_dir")

cd "$repo_root"
printf 'Agent environment (redacted): SAAKSHI_SERVER_URL=*** SAAKSHI_SUPERVISOR_KEY=*** SAAKSHI_PROBE=%s\n' "$probe"
printf 'Command:'
printf ' %q' "${command_args[@]}"
printf '\n'

if ((dry_run == 1)); then
  printf 'Dry run only; no deployment attempted.\n'
  exit 0
fi

command -v adk >/dev/null 2>&1 || fail "The adk command is not installed or is not on PATH."
"${command_args[@]}"
