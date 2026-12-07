# Arquitetura — Dashboard Campeonato Brasileiro Série A

| | |
|---|---|
| **Versão** | 2.0 |
| **Atualizado em** | 2026-12-06 |
| **Autor** | Michael Chaves |
| **Notação** | Diagrama de containers, inspirado no modelo C4 (nível 2) |

```mermaid
flowchart LR
    U[Usuário / navegador] -- HTML + HTMX --> W
    subgraph Container Docker :8501
        W[FastAPI + Jinja2<br>app/main.py] --> S[DataService<br>cache TTL 600 s]
        S --> E[ETL Polars<br>app/etl.py]
        S --> A[Análises<br>app/analytics]
        E --> C[Cliente httpx<br>app/football_api.py]
    end
    C -- 4 GETs em paralelo<br>X-Auth-Token --> F[(football-data.org v4)]
    U -. CDN .-> J[ECharts / HTMX]
```

Os arquivos [`arquitetura.excalidraw`](arquitetura.excalidraw) e [`arquitetura.svg`](arquitetura.svg) descrevem a **versão 1.0 (Streamlit)** e ficam como histórico até serem redesenhados.

## 1. Contexto e escopo

Aplicação web que mostra dados do Campeonato Brasileiro Série A (classificação, artilharia, jogos e análise por time). Os dados vêm de uma API pública e não são guardados em banco. O diagrama cobre o fluxo completo: consumo da API, processamento, visualização e a esteira de build e deploy.

## 2. Fluxo de dados em tempo de execução

| # | Origem → Destino | O que acontece |
|---|---|---|
| 1 | Ingestão → football-data.org | `FootballApi` (httpx assíncrono) faz `GET` em 4 endpoints em paralelo com o header `X-Auth-Token` |
| 2 | football-data.org → Ingestão | A API responde em JSON. HTTP 429 (limite) e outros erros viram mensagens claras |
| 3 | Ingestão → Transformação | O JSON bruto vai para `app/etl.py` |
| 4 | Transformação → Serviço | Linhas montadas com schema fixo geram DataFrames Polars com nomes em português, mais o formato longo `jogos` (uma linha por time por partida) |
| 5 | Serviço → Análises | `DataService` guarda o `Dataset` por 10 minutos; `app/analytics` calcula as visões da liga e do time |
| 6 | Análises → Páginas | FastAPI renderiza templates Jinja2 (porta 8501); os dados dos gráficos vão em JSON embutido na página |
| 7 | Usuário ↔ Páginas | Ao trocar de time, o HTMX busca só o conteúdo (`HX-Request`) e o ECharts redesenha os gráficos |

## 3. Componentes

| Componente | Arquivo(s) | Responsabilidade | Tecnologia |
|---|---|---|---|
| Ingestão | `app/football_api.py` | Cliente HTTP assíncrono, autenticação, timeout e mensagens de erro | httpx |
| Transformação (ETL) | `app/etl.py` | Converte o JSON em DataFrames com schema fixo | Polars |
| Camada de dados | `app/data.py` | `Dataset` + `DataService` com cache TTL e lock (cargas simultâneas compartilham uma requisição) | asyncio |
| Análises | `app/analytics/league.py`, `app/analytics/team.py` | Evolução rodada a rodada, rankings, radar, mando, faixas de adversário, sequências, calendário, projeção, próximo adversário | Polars |
| Web | `app/main.py`, `app/templates/`, `app/static/` | Rotas, templates, HTMX, gráficos e tema claro/escuro | FastAPI, Jinja2, HTMX, ECharts |
| Demonstração | `app/demo.py` | Temporada fictícia no formato da API (`DEMO_MODE=1` e testes) | — |
| Configuração | `.env` / variáveis de ambiente | `FOOTBALL_API_URL`, `FOOTBALL_API_TOKEN`, `CACHE_TTL_SECONDS`, `SCORERS_LIMIT`, `DEMO_MODE` | python-dotenv |

### Rotas

- `GET /`: visão geral do campeonato
- `GET /time/{id}`: análise do time (página inteira, ou só o conteúdo quando a requisição vem do HTMX)
- `GET /api/time/{id}`: relatório do time em JSON
- `GET /health`: verificação de saúde (usada no `HEALTHCHECK` do Docker)

### Endpoints consumidos

- `GET /competitions/BSA`: dados da temporada e rodada atual
- `GET /competitions/BSA/standings`: classificação
- `GET /competitions/BSA/matches`: partidas
- `GET /competitions/BSA/scorers?limit=30`: artilharia

## 4. CI/CD e deploy

1. Um push na branch `main` dispara o workflow `build-image.yml`, que primeiro roda os testes.
2. Se passarem, o workflow gera a imagem Docker (`python:3.12-slim`) e publica em `ghcr.io/michaelchavesnzy/brasileirao_serie_a:latest`.
3. Se o build terminar com sucesso, o workflow `deploy-vps-dokploy.yml` (`workflow_run`) chama o webhook do Dokploy.
4. O Dokploy, na VPS, baixa a imagem `:latest` e recria o container, que fica disponível em https://bsa.michaelhub.cloud.

Secrets usados: `GITHUB_TOKEN` (login no GHCR) e `DOKPLOY_WEBHOOK_URL`.

## 5. Decisões e restrições

- **Sem banco de dados.** Os dados são lidos sob demanda da API, o que basta para um dashboard de leitura.
- **Cache em memória de 10 minutos.** Requisições simultâneas esperam a mesma carga (lock). O plano gratuito da API permite cerca de 10 requisições por minuto, e cada carga completa faz 4. O cache vale por instância e se perde quando o container reinicia.
- **Segredos fora do código.** O token da API fica em variável de ambiente, e as URLs de deploy ficam nos secrets do GitHub.
- **Imagem única com tag `:latest`.** É simples, mas não guarda histórico para rollback. Se for preciso, uma melhoria é publicar também uma tag com o SHA do commit.
- **Container único e sem estado (stateless).** Pode ser recriado a qualquer momento sem perder dados.
- **Renderização no servidor.** As páginas chegam prontas do servidor; só os gráficos dependem de JavaScript. Isso mantém a lógica em Python e dispensa etapa de build no front.
- **Porta 8501 mantida.** A troca de Streamlit para Uvicorn mantém a porta para não exigir mudança no Dokploy.
