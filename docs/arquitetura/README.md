# Arquitetura — Dashboard Campeonato Brasileiro Série A

| | |
|---|---|
| **Versão** | 1.0 |
| **Atualizado em** | 2026-11-28 |
| **Autor** | Michael Chaves |
| **Notação** | Diagrama de containers, inspirado no modelo C4 (nível 2) |

![Diagrama de arquitetura](arquitetura.svg)

Arquivos:

- [`arquitetura.excalidraw`](arquitetura.excalidraw): fonte editável. Abra em [excalidraw.com](https://excalidraw.com) (menu → *Open*) ou com a extensão Excalidraw do VS Code.
- [`arquitetura.svg`](arquitetura.svg): exportação para visualização. Quando editar o `.excalidraw`, exporte o SVG de novo para manter os dois iguais.

## 1. Contexto e escopo

Aplicação web que mostra dados do Campeonato Brasileiro Série A (classificação, artilharia, jogos e análise por time). Os dados vêm de uma API pública e não são guardados em banco. O diagrama cobre o fluxo completo: consumo da API, processamento, visualização e a esteira de build e deploy.

## 2. Fluxo de dados em tempo de execução

| # | Origem → Destino | O que acontece |
|---|---|---|
| 1 | Ingestão → football-data.org | `FootballApi` faz `GET` em 4 endpoints com o header `X-Auth-Token` |
| 2 | football-data.org → Ingestão | A API responde em JSON. HTTP 429 (limite) e outros erros viram mensagens claras |
| 3 | Ingestão → Transformação | O JSON bruto vai para `etl/transform_json.py` |
| 4 | Transformação → Serviço | `json_normalize`, seleção de colunas e nomes em português geram os DataFrames |
| 5 | Serviço → Apresentação | `load_data()` devolve um dict de DataFrames, guardado em cache por 10 minutos |
| 6 | Apresentação → Dashboard | O Streamlit renderiza a página (porta 8501) com tabelas e gráficos Plotly |
| 7 | Usuário ↔ Dashboard | O usuário navega pelas abas *Geral* e *Time* e escolhe um clube |

## 3. Componentes

| Componente | Arquivo(s) | Responsabilidade | Tecnologia |
|---|---|---|---|
| Ingestão | `api/football.py` | Cliente HTTP da API, autenticação, timeout e tratamento de erros | requests |
| Transformação (ETL) | `etl/transform_json.py` | Converte o JSON em DataFrames tabulares | pandas |
| Camada de serviço | `services/data_loader.py` | Junta as fontes e aplica o cache (`st.cache_data`, TTL 600 s) | Streamlit, python-dotenv |
| Apresentação | `app.py`, `components/` | Abas, métricas, tabelas, gráficos e comparativo time x adversário | Streamlit, Plotly |
| Configuração | `.env` / variáveis de ambiente | `FOOTBALL_API_URL`, `FOOTBALL_API_TOKEN` | — |

### Endpoints consumidos

- `GET /competitions/BSA`: dados da temporada e rodada atual
- `GET /competitions/BSA/standings`: classificação
- `GET /competitions/BSA/matches`: partidas
- `GET /competitions/BSA/scorers?limit=15`: artilharia

## 4. CI/CD e deploy

1. Um push na branch `main` dispara o workflow `build-image.yml`.
2. O workflow gera a imagem Docker (`python:3.12-slim`) e publica em `ghcr.io/michaelchavesnzy/brasileirao_serie_a:latest`.
3. Se o build terminar com sucesso, o workflow `deploy-vps-dokploy.yml` (`workflow_run`) chama o webhook do Dokploy.
4. O Dokploy, na VPS, baixa a imagem `:latest` e recria o container, que fica disponível em https://bsa.michaelhub.cloud.

Secrets usados: `GITHUB_TOKEN` (login no GHCR) e `DOKPLOY_WEBHOOK_URL`.

## 5. Decisões e restrições

- **Sem banco de dados.** Os dados são lidos sob demanda da API, o que basta para um dashboard de leitura.
- **Cache em memória de 10 minutos.** O plano gratuito da API permite cerca de 10 requisições por minuto, e cada carga completa faz 4. O cache vale por instância e se perde quando o container reinicia.
- **Segredos fora do código.** O token da API fica em variável de ambiente, e as URLs de deploy ficam nos secrets do GitHub.
- **Imagem única com tag `:latest`.** É simples, mas não guarda histórico para rollback. Se for preciso, uma melhoria é publicar também uma tag com o SHA do commit.
- **Container único e sem estado (stateless).** Pode ser recriado a qualquer momento sem perder dados.
