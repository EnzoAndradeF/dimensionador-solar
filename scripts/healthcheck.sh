#!/usr/bin/env bash
# Health check HTTP simples para uso manual, cron, CI ou Zabbix.
# Uso:
#   ./scripts/healthcheck.sh [URL ...]
#   HEALTHCHECK_TIMEOUT=5 ./scripts/healthcheck.sh https://exemplo.com/health
# Sem URLs, testa o frontend local do Streamlit.
# Saída: uma linha por alvo. Código 0 = todos OK; 1 = pelo menos um falhou; 2 = uso inválido.

set -u

timeout_seconds="${HEALTHCHECK_TIMEOUT:-5}"

if ! [[ "$timeout_seconds" =~ ^[0-9]+([.][0-9]+)?$ ]]; then
  echo "ERRO HEALTHCHECK_TIMEOUT inválido: $timeout_seconds" >&2
  exit 2
fi

if ! command -v curl >/dev/null 2>&1; then
  echo "ERRO curl não encontrado no PATH" >&2
  exit 2
fi

if [[ $# -eq 0 ]]; then
  set -- "http://127.0.0.1:8501/_stcore/health"
fi

failures=0

for url in "$@"; do
  timestamp="$(date -Is)"
  result="$(curl --silent --show-error --location --max-time "$timeout_seconds" \
    --output /dev/null --write-out '%{http_code} %{time_total}' "$url" 2>/dev/null)"
  curl_status=$?

  http_code="${result%% *}"
  elapsed="${result##* }"

  if [[ $curl_status -eq 0 && "$http_code" =~ ^2[0-9][0-9]$ ]]; then
    printf '%s OK   %s HTTP %s tempo=%ss\n' "$timestamp" "$url" "$http_code" "$elapsed"
  else
    failures=$((failures + 1))
    printf '%s FAIL %s HTTP %s tempo=%ss curl_exit=%s\n' \
      "$timestamp" "$url" "${http_code:-000}" "${elapsed:-0}" "$curl_status"
  fi
done

if [[ $failures -gt 0 ]]; then
  exit 1
fi

exit 0
