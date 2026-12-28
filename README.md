# Dimensionador Solar

Aplicação web para dimensionamento fotovoltaico e verificação de compatibilidade entre painéis, inversores e entradas MPPT.

**Produção:** https://dimensionador-solar.duckdns.org  
**Versão:** 2.0.1  
**Stack principal:** Python, Streamlit, FastAPI, PostgreSQL, Docker Compose, Nginx, AWS EC2 e GitHub Actions
## Sumário
- [O que o projeto faz](#o-que-o-projeto-faz)
- [Camada de borda, DNS e TLS](#camada-de-borda-dns-e-tls)
- [Camada de proxy](#camada-de-proxy)
- [Camada de frontend](#camada-de-frontend)
- [Camada de backend/API](#camada-de-backendapi)
- [Camada de dados](#camada-de-dados)
- [Camada de contêineres](#camada-de-contêineres)
- [Camada de cloud e host](#camada-de-cloud-e-host)
- [CI/CD](#cicd)
  - [Integração contínua — `docker-ci.yml`](#integração-contínua--docker-ciyml)
  - [Entrega contínua — `docker-cd.yml`](#entrega-contínua--docker-cdyml)
- [Segurança](#segurança)

## O que o projeto faz

- Calcula quantidades de painéis por inversor e por entrada MPPT.
- Considera limites elétricos, temperatura e compatibilidade dos equipamentos.
- Compara parâmetros entre painéis fotovoltaicos.
- Permite consultar equipamentos disponíveis.
- Possui área administrativa para cadastrar, editar, excluir e alterar a disponibilidade de painéis e inversores.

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
