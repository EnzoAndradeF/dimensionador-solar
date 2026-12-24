# Dimensionador Solar

Aplicação web para dimensionamento fotovoltaico e verificação de compatibilidade entre painéis, inversores e entradas MPPT.

**Produção:** https://dimensionador-solar.duckdns.org  
**Versão:** 2.0.0  
**Stack principal:** Python, Streamlit, FastAPI, PostgreSQL, Docker Compose, Nginx, AWS EC2 e GitHub Actions

## O que o projeto faz

- Calcula quantidades de painéis por inversor e por entrada MPPT.
- Considera limites elétricos, temperatura e compatibilidade dos equipamentos.
- Compara parâmetros entre painéis fotovoltaicos.
- Permite consultar equipamentos disponíveis.
- Possui área administrativa para cadastrar, editar, excluir e alterar a disponibilidade de painéis e inversores.
- Mantém os dados em PostgreSQL e expõe as regras de negócio por uma API REST.

## Arquitetura em camadas

```mermaid
flowchart LR
    U[Usuário] -->|HTTPS 443| D[DuckDNS]
    D --> N[Nginx reverse proxy]
    N -->|/| F[Frontend Streamlit :8501]
    N -->|/api/| B[Backend FastAPI :8000]
    F -->|HTTP interno| B
    B -->|SQLAlchemy| P[(PostgreSQL 15 :5432)]

    G[GitHub] --> CI[GitHub Actions CI]
    CI -->|build e push| H[Docker Hub]
    CI -->|sucesso na main| CD[GitHub Actions CD]
    CD -->|SSH| E[AWS EC2]
    H -->|pull das imagens| E
    E --> N
```

Os serviços rodam em contêineres separados e são orquestrados por Docker Compose em uma instância AWS EC2.

## Camada de borda, DNS e TLS

- **DuckDNS:** resolve `dimensionador-solar.duckdns.org` para a instância EC2.
- **HTTPS:** o acesso público principal é feito pela porta 443.
- **Let's Encrypt/Certbot:** certificados montados no contêiner Nginx a partir de `/etc/letsencrypt` do host.
- **TLS:** Nginx configurado para TLS 1.2 e TLS 1.3.
- **Redirecionamento:** requisições HTTP na porta 80 são redirecionadas para HTTPS.

## Camada de proxy

O **Nginx** é o ponto de entrada da aplicação:

| Rota pública | Destino interno | Função |
|---|---|---|
| `/` | `frontend:8501` | Interface Streamlit |
| `/api/` | `backend:8000` | API FastAPI |

Responsabilidades:

- terminação TLS;
- reverse proxy;
- suporte a WebSocket para o Streamlit;
- repasse de headers como `Host`, `X-Real-IP`, `X-Forwarded-For` e `X-Forwarded-Proto`;
- isolamento do backend, que não publica porta diretamente no host.

## Camada de frontend

- **Tecnologia:** Streamlit.
- **Porta interna:** 8501.
- **Responsabilidades:**
  - parâmetros globais de dimensionamento;
  - seleção de painéis e inversores;
  - exibição dos resultados;
  - comparação entre painéis;
  - login administrativo;
  - gestão de equipamentos e disponibilidade.
- **Comunicação:** consome a API pela rede interna do Docker Compose usando `API_URL=http://backend:8000`.

## Camada de backend/API

- **Tecnologia:** FastAPI com Uvicorn.
- **Porta interna:** 8000.
- **Responsabilidades:**
  - regras de dimensionamento e compatibilidade MPPT;
  - autenticação e autorização;
  - CRUD de painéis e inversores;
  - comparação de equipamentos;
  - validação de entrada e saída com Pydantic;
  - acesso ao banco com SQLAlchemy.

Principais grupos de rotas:

| Grupo | Exemplos |
|---|---|
| Autenticação | `POST /auth/register`, `POST /auth/login` |
| Painéis | `GET /paineis/`, `POST /paineis/`, `PUT /paineis/{id}`, `DELETE /paineis/{id}` |
| Inversores | `GET /inversores/`, `POST /inversores/`, `PUT /inversores/{id}`, `DELETE /inversores/{id}` |
| Dimensionamento | `POST /dimensionar/` |
| Comparação | `GET /paineis/comparar/` |

As operações de escrita e gestão exigem usuário administrador autenticado.

## Camada de dados

- **Banco:** PostgreSQL 15 Alpine.
- **Porta interna:** 5432.
- **Persistência:** volume Docker `postgres_data`.
- **ORM:** SQLAlchemy.
- **Healthcheck:** `pg_isready` verifica se o banco está pronto antes de o backend iniciar.

Entidades principais:

| Tabela | Conteúdo |
|---|---|
| `users` | usuários, hash de senha e papel (`user`/`admin`) |
| `paineis` | fabricante, modelo, potência, tensões, correntes, coeficiente térmico e disponibilidade |
| `inversores` | fabricante, modelo, potência, limites de tensão e disponibilidade |
| `inversor_mppts` | número da MPPT, correntes e quantidade máxima de strings |

## Camada de contêineres

O `docker-compose.yml` define quatro serviços:

| Serviço | Imagem/build | Porta | Observação |
|---|---|---:|---|
| `db` | `postgres:15-alpine` | 5432 | volume persistente e healthcheck |
| `backend` | build de `./backend` | 8000 interna | depende do banco saudável |
| `frontend` | build de `./frontend` | 8501 | depende do backend |
| `proxy` | `nginx:alpine` | 80/443 | entrada pública e TLS |

Características:

- imagens do frontend e backend publicadas no Docker Hub;
- `restart: always` nos serviços;
- comunicação por nomes de serviço na rede do Compose;
- variáveis sensíveis fornecidas por ambiente;
- backend acessível apenas pela rede interna e pelo proxy.

## Camada de cloud e host

- **AWS EC2:** host Linux que executa o Docker Compose em produção.
- **Docker Compose:** orquestra os contêineres no host.
- **DuckDNS:** nome público da aplicação.
- **Certbot/Let's Encrypt:** certificados TLS no host, montados como somente leitura no Nginx.

O projeto é uma aplicação conteinerizada em uma única instância. Ele não usa, atualmente, ECS, EKS, Load Balancer ou banco gerenciado.

## CI/CD

### Integração contínua — `docker-ci.yml`

Disparada em push e pull request para `main`:

1. Checkout do repositório.
2. Auditoria de segurança:
   - **Gitleaks:** procura vazamento de credenciais;
   - **Trivy:** analisa vulnerabilidades no sistema de arquivos.
3. Em push para `main`, após a auditoria:
   - login no Docker Hub;
   - build da imagem do backend;
   - build da imagem do frontend;
   - push das imagens com tag `latest`.

### Entrega contínua — `docker-cd.yml`

Disparada quando o workflow de CI termina com sucesso:

1. Conecta na EC2 por SSH usando secrets do GitHub.
2. Atualiza o repositório no servidor com `git pull origin main`.
3. Para os contêineres com `docker compose down`.
4. Baixa as imagens atualizadas com `docker compose pull`.
5. Recria os serviços com `docker compose up -d --force-recreate`.
6. Remove recursos Docker não utilizados com `docker system prune -af`.

## Segurança

Medidas presentes no projeto:

- HTTPS com TLS 1.2/1.3;
- redirecionamento HTTP → HTTPS;
- senhas armazenadas com hash bcrypt;
- autenticação com JWT;
- autorização por papel para operações administrativas;
- segredos fora do código, via variáveis de ambiente e GitHub Secrets;
- `.env`, chaves e certificados ignorados pelo Git;
- Gitleaks e Trivy no pipeline;
- backend sem porta pública direta no host;
- certificados montados como somente leitura no Nginx.

Cuidados operacionais importantes:

- restringir no Security Group qualquer porta que não precise ser pública;
- revisar a exposição das portas 5432 e 8501 no Compose;
- evitar depender apenas da tag `latest` para rollback;
- manter backup testado do volume PostgreSQL;
- rotacionar segredos e revisar acessos administrativos.

## Estrutura do repositório

```text
.
├── backend/
│   ├── auth.py          # autenticação JWT e autorização
│   ├── database.py      # conexão e sessão SQLAlchemy
│   ├── main.py          # rotas FastAPI e regras de dimensionamento
│   ├── models.py        # modelos do banco
│   ├── schemas.py       # schemas Pydantic
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── app.py           # interface Streamlit
│   ├── Dockerfile
│   └── requirements.txt
├── nginx/
│   └── nginx.conf       # reverse proxy, TLS e rotas
├── .github/workflows/
│   ├── docker-ci.yml    # auditoria, build e push
│   └── docker-cd.yml    # deploy na EC2 via SSH
├── docker-compose.yml
├── .dockerignore
└── .gitignore
```

## Como executar localmente

### Pré-requisitos

- Docker
- Docker Compose

### Variáveis de ambiente

Crie um arquivo `.env` na raiz do projeto:

```env
POSTGRES_USER=solar_user
POSTGRES_PASSWORD=troque-esta-senha
POSTGRES_DB=dimensionador_db
SECRET_KEY=troque-esta-chave
DOCKERHUB_USERNAME=enzoandradef
```

Não versione o `.env`.

### Subir aplicação e banco

Para desenvolvimento local, suba banco, backend e frontend sem depender dos certificados de produção do Nginx:

```bash
docker compose up -d --build db backend frontend
```

Acesse:

```text
http://localhost:8501
```

Verifique os serviços:

```bash
docker compose ps
docker compose logs -f backend frontend db
```

Para parar:

```bash
docker compose down
```

> O serviço `proxy` espera certificados válidos em `/etc/letsencrypt`, como no ambiente de produção. Para rodar o Compose completo localmente, ajuste os caminhos de certificado ou use um certificado local de desenvolvimento.

## Operação e troubleshooting

Comandos úteis no servidor:

```bash
docker compose ps
docker compose logs -f proxy frontend backend db
docker compose pull
docker compose up -d
curl -I https://dimensionador-solar.duckdns.org
```

Ordem rápida de investigação quando o site não abre:

1. DNS resolve para a EC2?
2. Nginx está ativo e respondendo em 80/443?
3. Frontend responde internamente em 8501?
4. Backend responde internamente em 8000?
5. PostgreSQL está saudável?
6. O que os logs mostram no horário do início do problema?
7. Houve deploy, troca de certificado ou mudança de Security Group?

## Limitações e próximos passos

Melhorias planejadas para evoluir a evidência de CloudOps/DevOps:

- adicionar testes automatizados no CI;
- criar healthchecks HTTP para frontend e backend;
- publicar imagens com tag de versão e commit, além de `latest`;
- automatizar backup e teste de restauração do PostgreSQL;
- adicionar métricas, dashboard e alertas;
- reduzir exposição de portas no host;
- executar contêineres com usuário não-root;
- fixar versões de dependências e actions;
- documentar rollback e runbook de incidente.

## Autor

Projeto desenvolvido e mantido por **Enzo Andrade Ferreira** como aplicação prática de Python, contêineres, AWS, automação de deploy e operação de serviços.
