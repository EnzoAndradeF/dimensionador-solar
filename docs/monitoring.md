# Monitoramento do Dimensionador Solar

## Objetivo

Ter evidência prática de operação/monitoramento sem colocar Zabbix/Grafana no
Compose principal de produção:

1. health check HTTP em Bash e Python;
2. endpoint seguro de saúde na API;
3. lab local separado com Zabbix Server, Zabbix Web, banco do Zabbix,
   Zabbix Agent e Grafana;
4. simulação de incidente com alerta, investigação, recuperação e registro.

> Segurança: Zabbix e Grafana deste lab escutam só em `127.0.0.1`. Não
> publique essas portas na EC2/internet sem autenticação forte, HTTPS e uma
> decisão explícita de operação.

## Arquitetura do lab

```text
Dimensionador Solar local/produção
  frontend Streamlit :8501/_stcore/health
  backend FastAPI    /health/live e /health/ready
            |
            | web scenario / item HTTP
            v
Zabbix Server ---- Zabbix Web :8080 (localhost)
      |                  |
      |                  +---- Grafana :3000 (localhost, plugin Zabbix)
      +---- Zabbix Agent (container do lab)
      +---- PostgreSQL do Zabbix
```

O agent em container serve para aprender host/item/trigger. Ele enxerga o
próprio container, não o host inteiro. Para métricas reais de CPU/memória/
disco do computador ou da EC2, o próximo passo é instalar o agent no host ou
usar CloudWatch, com acesso restrito.

## Health checks

Frontend local:

```bash
./scripts/healthcheck.sh
python3 scripts/healthcheck.py
```

Vários alvos:

```bash
./scripts/healthcheck.sh \
  http://127.0.0.1:8501/_stcore/health \
  https://dimensionador-solar.duckdns.org/api/health/ready

python3 scripts/healthcheck.py --json --timeout 5 \
  http://127.0.0.1:8501/_stcore/health \
  https://dimensionador-solar.duckdns.org/api/health/ready
```

Regras:

- HTTP 2xx = OK;
- timeout, erro de conexão ou HTTP fora de 2xx = falha;
- código de saída `0` = todos OK;
- código de saída `1` = pelo menos um alvo falhou.

Endpoints da API:

| Endpoint | Significado | Expõe detalhe interno? |
|---|---|---|
| `/health/live` | processo da API responde | Não |
| `/health/ready` | API responde e consegue fazer `SELECT 1` no banco | Não; em falha retorna só `503 {"status":"unavailable"}` |

## Subir o lab Zabbix + Grafana

Na raiz do repositório:

```bash
cp monitoring/.env.example monitoring/.env
```

Edite `monitoring/.env` e troque as senhas. Depois:

```bash
docker compose --env-file monitoring/.env \
  -f monitoring/docker-compose.monitoring.yml config

docker compose --env-file monitoring/.env \
  -f monitoring/docker-compose.monitoring.yml up -d

docker compose --env-file monitoring/.env \
  -f monitoring/docker-compose.monitoring.yml ps
```

Acessos:

- Zabbix: <http://127.0.0.1:8080> — usuário inicial padrão `Admin`, senha
  inicial padrão `zabbix`. Troque na primeira entrada.
- Grafana: <http://127.0.0.1:3000> — usuário/senha definidos em
  `monitoring/.env`.

Parar sem apagar dados:

```bash
docker compose --env-file monitoring/.env \
  -f monitoring/docker-compose.monitoring.yml down
```

Apagar também os volumes do lab, só se quiser recomeçar do zero:

```bash
docker compose --env-file monitoring/.env \
  -f monitoring/docker-compose.monitoring.yml down -v
```

## Configurar no Zabbix

### 1. Host do agent do lab

Em **Data collection → Hosts → Create host**:

- Host name: `dimensionador-host-lab`
- Groups: `Linux servers` ou crie `Dimensionador Solar`
- Interface Agent: DNS `zabbix-agent`, porta `10050`
- Template: `Linux by Zabbix agent`

Confira em **Monitoring → Latest data** se CPU, memória, disco e uptime do
container do agent aparecem.

### 2. Host web/API

Crie outro host, por exemplo `dimensionador-web`, sem depender do agent.
Depois crie um **web scenario**:

- Name: `Dimensionador Solar - frontend`
- URL local: `http://host.docker.internal:8501/_stcore/health`
  - Se `host.docker.internal` não resolver no Linux, use o IP da interface
    do host ou monitore a URL pública.
- URL pública: `https://dimensionador-solar.duckdns.org/`
- Required status codes: `200`
- Timeout: `5s`
- Update interval: `1m`

Repita para a API quando o endpoint estiver publicado:

- URL pública: `https://dimensionador-solar.duckdns.org/api/health/ready`
- Required status codes: `200`

Conceitos:

| Conceito | O que é |
|---|---|
| Host | alvo monitorado: servidor, site, API ou container |
| Item | dado coletado: status HTTP, tempo de resposta, CPU, disco |
| Trigger | regra que vira problema, ex.: HTTP diferente de 200 por 2 min |
| Severidade | impacto do problema: informação, aviso, médio, alto, desastre |
| Manutenção | janela planejada para não alertar durante update/teste |
| Latest data | último valor coletado |
| Problems | alertas ativos e histórico de incidentes |

### 3. Triggers sugeridas

- Frontend indisponível: web scenario falhou / status diferente de 200.
  Severidade: **High**.
- API indisponível: `/health/ready` diferente de 200. Severidade: **High**.
- Tempo de resposta alto: média acima do limite definido por alguns minutos.
  Severidade: **Warning** ou **Average**.
- Disco acima de 85%: **Warning**; acima de 95%: **High**.
- Memória/CPU sustentada alta: **Warning/Average**, evitando alerta por pico
  de poucos segundos.

Alerta bom é acionável: diz o que quebrou, desde quando, impacto provável e
onde investigar. Alerta que dispara toda hora sem ação vira ruído.

## Configurar no Grafana

1. Entre em <http://127.0.0.1:3000>.
2. Vá em **Connections → Data sources → Add data source → Zabbix**.
3. URL da API do Zabbix dentro da rede do Compose:
   `http://zabbix-web:8080/api_jsonrpc.php`
4. Usuário/senha: os do Zabbix, já com a senha trocada.
5. Salve e teste a conexão.
6. Crie um dashboard `Dimensionador Solar - operação` com painéis:
   - status do frontend;
   - status da API;
   - tempo de resposta;
   - CPU e memória do host/agent;
   - uso de disco;
   - problemas recentes do Zabbix.

Grafana visualiza; quem coleta, guarda histórico e gera problema é o Zabbix.

## Simulação de incidente

Faça localmente, sem derrubar produção:

1. Suba a aplicação local e confirme o health check OK.
2. Suba o lab de monitoramento e confirme dashboard verde.
3. Pare só o frontend local:

   ```bash
   docker compose stop frontend
   ```

4. Rode o health check e veja código de saída `1`:

   ```bash
   ./scripts/healthcheck.sh http://127.0.0.1:8501/_stcore/health; echo $?
   ```

5. Espere o Zabbix abrir problema e confira o Grafana.
6. Investigue como em plantão:

   ```bash
   docker compose ps
   docker compose logs --tail=100 frontend backend proxy
   curl -i http://127.0.0.1:8501/_stcore/health
   ss -ltnp | grep -E '8501|8000|80|443'
   ```

7. Restaure:

   ```bash
   docker compose start frontend
   ./scripts/healthcheck.sh http://127.0.0.1:8501/_stcore/health
   ```

8. Confirme recuperação no Zabbix/Grafana.
9. Registre: sintoma, impacto, causa, correção, validação e prevenção.

## Limitações honestas

- Este lab não é monitoramento de produção 24h.
- O agent em container não mede o host inteiro.
- Não há notificação externa configurada, como e-mail/Telegram.
- Não há backup dos volumes do Zabbix/Grafana.
- Antes de manter isso numa EC2 pequena, medir CPU/memória/disco e restringir
  acesso por VPN, túnel SSH ou autenticação forte com HTTPS.
