#!/usr/bin/env bash
# DAST da API com OWASP ZAP (#313). Sobe a imagem de produção (Dockerfile) com um
# Postgres descartável numa rede Docker isolada, entra como ADMIN e roda o
# zap-api-scan sobre o contrato. Nunca apontar para a homologação: o scan ativo
# grava e apaga dados.
#
# Uso: bash .zap/run.sh            (relatórios em .zap/out/)
# Mesmo script no CI (.github/workflows/zap.yml) e na máquina local.
set -euo pipefail

cd "$(dirname "$0")/.."
export MSYS_NO_PATHCONV=1   # Git Bash no Windows: não converter /zap/wrk em caminho do Windows

ZAP_IMAGE=${ZAP_IMAGE:-ghcr.io/zaproxy/zaproxy:stable}
ZAP_MAX_MINUTES=${ZAP_MAX_MINUTES:-30}
net=desafiox-zap
out=.zap/out
email=zap-admin@example.com
password=$(od -An -N16 -tx1 /dev/urandom | tr -d ' \n')

cleanup() { docker rm -f desafiox-zap-api desafiox-zap-db >/dev/null 2>&1 || true; docker network rm "$net" >/dev/null 2>&1 || true; }
trap cleanup EXIT
cleanup

rm -rf "$out" && mkdir -p "$out" && chmod 777 "$out"   # o ZAP grava como o usuário zap (uid 1000)

docker build -q -t desafiox-api:zap . >/dev/null
docker network create "$net" >/dev/null
docker run -d --name desafiox-zap-db --network "$net" \
  -e POSTGRES_DB=desafiox -e POSTGRES_USER=desafiox -e POSTGRES_PASSWORD=zap \
  postgres:17 >/dev/null
until docker exec desafiox-zap-db pg_isready -q -U desafiox -d desafiox; do sleep 1; done

docker run -d --name desafiox-zap-api --network "$net" --network-alias api \
  -e DJANGO_SECRET_KEY="zap-$password" \
  -e DJANGO_ALLOWED_HOSTS=api,localhost \
  -e POSTGRES_DB=desafiox -e POSTGRES_USER=desafiox -e POSTGRES_PASSWORD=zap \
  -e POSTGRES_HOST=desafiox-zap-db -e POSTGRES_PORT=5432 \
  -e DJANGO_SUPERUSER_EMAIL="$email" -e DJANGO_SUPERUSER_PASSWORD="$password" \
  desafiox-api:zap >/dev/null

# O CMD da imagem migra antes de subir o gunicorn: esperar a API responder.
up=0
for _ in $(seq 60); do
  docker exec desafiox-zap-api python -c "import urllib.request as u; u.urlopen(u.Request('http://localhost:8000/api/auth/csrf', headers={'X-Forwarded-Proto': 'https'}))" 2>/dev/null && { up=1; break; }
  sleep 2
done
if [ "$up" -ne 1 ]; then
  echo "A API não respondeu em 120 s. Log do container:" >&2
  docker logs --tail 50 desafiox-zap-api >&2 || true
  exit 1
fi
docker exec desafiox-zap-api python manage.py createsuperuser --noinput >/dev/null

# Login pelo mesmo fluxo do front (csrf -> sessions/password). Os cookies vêm com
# Secure, então são lidos do Set-Cookie em vez de um cookie jar.
cookies=$(docker exec -i -e EMAIL="$email" -e PASSWORD="$password" desafiox-zap-api python - <<'PY'
import json, os, urllib.request as u
from http.cookies import SimpleCookie

base = "http://localhost:8000"
https = {"X-Forwarded-Proto": "https", "Referer": "https://localhost:8000/"}

def cookies_of(resp):
    jar = SimpleCookie()
    for header in resp.headers.get_all("Set-Cookie") or []:
        jar.load(header)
    return {k: m.value for k, m in jar.items()}

csrf = cookies_of(u.urlopen(u.Request(base + "/api/auth/csrf", headers=https)))["csrftoken"]
body = json.dumps({"email": os.environ["EMAIL"], "password": os.environ["PASSWORD"]}).encode()
login = u.urlopen(u.Request(base + "/api/auth/sessions/password", data=body, method="POST", headers={
    **https, "Content-Type": "application/json", "X-CSRFToken": csrf, "Cookie": f"csrftoken={csrf}"}))
jar = cookies_of(login)  # o login gira o token CSRF: usar o novo
print(jar["sessionid"], jar.get("csrftoken", csrf))
PY
)
read -r session csrf <<<"$cookies"

# Cópia do contrato para o scan: servidor da rede Docker e sem o logout, que
# derrubaria a sessão no meio do scan ativo.
uv run --no-project --with pyyaml python - "$out/openapi.yaml" <<'PY'
import sys, yaml
spec = yaml.safe_load(open("docs/api/openapi.yaml", encoding="utf-8"))
spec["servers"] = [{"url": "http://api:8000"}]
spec["paths"].pop("/api/auth/logout")
yaml.safe_dump(spec, open(sys.argv[1], "w", encoding="utf-8"), allow_unicode=True, sort_keys=False)
PY
cp .zap/rules.tsv "$out/rules.tsv"

# Cabeçalhos em toda requisição do ZAP (regras do Replacer): sessão do admin,
# CSRF para as escritas e o X-Forwarded-Proto que o Caddy põe em produção (sem
# ele, SECURE_SSL_REDIRECT responde 301 a tudo).
headers=(
  "X-Forwarded-Proto|https"
  "Cookie|sessionid=$session;csrftoken=$csrf"   # sem espaço: o ZAP quebra o -z nos espaços
  "X-CSRFToken|$csrf"
  "Referer|https://api:8000/"
)
z="-config scanner.maxScanDurationInMins=$ZAP_MAX_MINUTES -config scanner.maxRuleDurationInMins=5"
for i in "${!headers[@]}"; do
  name=${headers[$i]%%|*}; value=${headers[$i]#*|}
  z+=" -config replacer.full_list($i).description=h$i -config replacer.full_list($i).enabled=true"
  z+=" -config replacer.full_list($i).matchtype=REQ_HEADER -config replacer.full_list($i).matchstr=$name"
  z+=" -config replacer.full_list($i).regex=false -config replacer.full_list($i).replacement=$value"
done

wrk=$(cd "$out" && (pwd -W 2>/dev/null || pwd))
status=0
docker run --rm --network "$net" -v "$wrk:/zap/wrk:rw" "$ZAP_IMAGE" \
  zap-api-scan.py -t /zap/wrk/openapi.yaml -f openapi -c rules.tsv -I \
  -r report.html -J report.json -w report.md -z "$z" || status=$?
rm -f "$out/openapi.yaml"

# Se o scan derrubou a sessão no meio, o resto rodou sem login e o verde não vale.
if ! docker exec -e SESSION="$session" desafiox-zap-api python -c "import os, urllib.request as u; u.urlopen(u.Request('http://localhost:8000/api/auth/me', headers={'X-Forwarded-Proto': 'https', 'Cookie': 'sessionid=' + os.environ['SESSION']}))" 2>/dev/null; then
  echo "A sessão do admin caiu durante o scan: parte dele rodou sem login." >&2
  exit 1
fi
# -I: só as regras marcadas FAIL em rules.tsv derrubam o job (saída 1); 3 = erro do ZAP.
exit "$status"
