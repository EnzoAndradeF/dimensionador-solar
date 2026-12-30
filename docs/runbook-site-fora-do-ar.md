# Runbook: site fora do ar

Use quando o Dimensionador Solar não abrir, responder erro ou ficar lento.
Objetivo: confirmar impacto, isolar a camada com falha, mitigar com segurança,
escalar com evidência e registrar.

## 1. Confirmar impacto

```bash
./scripts/healthcheck.sh \
  https://dimensionador-solar.duckdns.org/ \
  https://dimensionador-solar.duckdns.org/api/health/ready

curl -I https://dimensionador-solar.duckdns.org/
curl -i https://dimensionador-solar.duckdns.org/api/health/ready
```

Anote:

- horário de início percebido;
- quem é afetado: todos, um usuário ou só monitoramento;
- sintoma: não resolve DNS, timeout, erro TLS, HTTP 502/503, tela branca,
  login/API falhando;
- houve deploy, update ou mudança recente?

## 2. Classificar

| Situação | Prioridade sugerida |
|---|---|
| Site/API fora para todos | Alta/crítica |
| Site abre, mas cálculo/API falha | Alta |
| Lentidão sem queda total | Média |
| Um usuário/rede específica | Baixa/média |
| Alerta sem impacto confirmado | Investigar antes de escalar |

## 3. Investigar por camadas

### DNS e rede

```bash
dig +short dimensionador-solar.duckdns.org
ping -c 3 dimensionador-solar.duckdns.org
curl -vkI https://dimensionador-solar.duckdns.org/
```

Se DNS não resolve ou aponta para IP errado, o problema está antes da
aplicação: DuckDNS, DNS público ou IP da EC2.

### Host/EC2

No servidor:

```bash
uptime
free -h
df -h
docker ps
docker stats --no-stream
```

Disco cheio, memória esgotada ou container reiniciando explicam muita queda.

### Proxy/Nginx

```bash
docker compose logs --tail=100 proxy
docker compose exec proxy nginx -t
ss -ltnp | grep -E ':80|:443'
```

HTTP 502/503 geralmente significa proxy no ar, mas frontend/backend fora,
lento ou recusando conexão.

### Frontend Streamlit

```bash
docker compose ps frontend
docker compose logs --tail=100 frontend
curl -i http://127.0.0.1:8501/_stcore/health
```

### Backend/API

```bash
docker compose ps backend
docker compose logs --tail=100 backend
docker compose exec backend python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=5).read().decode())"
```

`/health/live` OK e `/health/ready` falhando aponta para banco/conexão do
backend, não para o processo da API morto.

### Banco PostgreSQL

```bash
docker compose ps db
docker compose logs --tail=100 db
docker compose exec db pg_isready
df -h
```

Não apague volume nem rode comando destrutivo em incidente sem backup e
autorização. Banco fora do ar é caso de escalar com evidência se a correção
não for simples e segura.

## 4. Mitigar com segurança

Ações geralmente seguras, se a causa estiver clara:

```bash
docker compose restart frontend
docker compose restart backend
docker compose restart proxy
```

Antes de reiniciar, capture logs recentes. Evite `docker compose down -v`:
o `-v` apaga volumes e pode destruir dados.

Se houve deploy recente e a falha começou logo depois, considere rollback da
imagem/commit anterior conforme o processo do projeto, registrando horário e
versão.

## 5. Escalar com evidência

Ao escalar para outra pessoa/plantão, envie:

```text
Incidente: Dimensionador Solar indisponível
Início: AAAA-MM-DD HH:MM America/Fortaleza
Impacto: site/API fora para todos / parcial
Sintoma: HTTP 502 em / e timeout em /api/health/ready
Checagens: DNS OK; proxy OK; frontend parado; backend OK; banco OK
Logs: trecho relevante sem senha/token
Ação tentada: restart do frontend às HH:MM, sem recuperação
Próximo passo pedido: verificar ...
```

Nunca envie senha, token, `.env`, chave privada ou dado de cliente no chamado.

## 6. Validar recuperação

```bash
./scripts/healthcheck.sh \
  https://dimensionador-solar.duckdns.org/ \
  https://dimensionador-solar.duckdns.org/api/health/ready

docker compose ps
```

Confirme também no navegador e no dashboard/alerta. Só feche quando o serviço
estiver respondendo e o monitoramento voltar ao normal.

## 7. Registrar e passar turno

```text
Sintoma:
Impacto:
Início/fim:
Causa raiz ou hipótese:
Correção aplicada:
Validação:
Prevenção/próxima ação:
Pendências para o próximo turno:
```

Passagem de turno boa deixa contexto: o que aconteceu, o que já foi tentado,
o que observar e quando escalar de novo.
