# ⚽ Brasileirão Série A · Análises

Aplicação web para acompanhar o Campeonato Brasileiro Série A e **avaliar a
fundo o desempenho de cada time**: classificação, artilharia, tendências,
mando de campo, calendário restante, projeção de pontos e comparação com o
próximo adversário.

🔗 **Acesse online:** https://bsa.michaelhub.cloud/

------------------------------------------------------------------------

## 🧱 Stack

| Camada | Tecnologia |
|---|---|
| Servidor web | **FastAPI** + Uvicorn |
| Páginas | **Jinja2** (HTML renderizado no servidor) + **HTMX** (troca de time sem recarregar) |
| Gráficos | **Apache ECharts** (SVG, tema claro/escuro) |
| Dados | **Polars** |
| Cliente HTTP | **httpx** assíncrono (4 endpoints em paralelo) |
| Estilo | CSS próprio, responsivo, sem etapa de build |
| Testes | pytest + respx |

A versão anterior era Streamlit + Plotly + pandas.

------------------------------------------------------------------------

## 📊 O que a aplicação mostra

### Visão geral (`/`)
- Números da temporada: jogos, gols, média por jogo, % de jogos com 3+ gols
- Distribuição de resultados (mandante, empate, visitante)
- Classificação com faixas (Libertadores, pré-Libertadores, Sul-Americana, Z4), aproveitamento e últimos 5 jogos
- Corrida pelo topo: pontos acumulados dos 6 primeiros, rodada a rodada
- Ataque x defesa: gols marcados e sofridos por jogo de todos os times
- Artilharia, gols por rodada e placares mais comuns
- Melhores mandantes e melhores visitantes

### Análise do time (`/time/{id}`)
| Visão | O que responde |
|---|---|
| **Perfil** | Posição, campanha, saldo, forma e distância para o líder, G4, G6 e Z4 |
| **Indicadores** | Pontos por jogo (temporada e últimos 10), ataque e defesa com ranking na liga, jogos sem sofrer/sem marcar, sequência atual |
| **Leitura rápida** | Destaques gerados automaticamente (pontos fortes, fracos, mando, sequência, calendário) |
| **Perfil x média da liga** | Radar com 6 indicadores normalizados (ataque, defesa, mandante, visitante, momento, solidez) e o ranking de cada um |
| **Posição rodada a rodada** | Trajetória na tabela com as faixas de G4, pré-Libertadores e Z4 |
| **Pontos x linhas de corte** | Pontos acumulados comparados ao líder, ao 4º e ao 17º de cada rodada |
| **Gols por jogo** | Marcados e sofridos em cada rodada, com adversário e placar no tooltip |
| **Casa x fora** | Campanha e aproveitamento separados por mando |
| **Contra quem pontua** | Aproveitamento contra Top 6, meio de tabela, parte de baixo e Z4 |
| **Próximo jogo** | Comparativo em 8 critérios (inclui o aproveitamento de cada um no mando do jogo) e resultado do 1º turno |
| **Calendário restante** | Próximos jogos com dificuldade, posição média dos adversários e ranking de dificuldade do calendário |
| **Projeção** | Pontos finais no ritmo da temporada e no ritmo recente, comparados às linhas de corte projetadas |
| **Artilheiros e gols por partida** | Participação de cada artilheiro nos gols do time e distribuição de gols marcados/sofridos |

Também há uma API JSON com o relatório completo: `GET /api/time/{id}`.

------------------------------------------------------------------------

## 🌐 Fonte de dados

API pública [football-data.org](https://www.football-data.org/documentation/quickstart) (v4):

- `GET /competitions/BSA`: temporada e rodada atual
- `GET /competitions/BSA/standings`: classificação
- `GET /competitions/BSA/matches`: partidas
- `GET /competitions/BSA/scorers?limit=30`: artilharia

As respostas ficam em cache por 10 minutos (o plano gratuito permite cerca de 10 requisições por minuto).

------------------------------------------------------------------------

## 🏗️ Arquitetura

Detalhes em [docs/arquitetura](docs/arquitetura/README.md).

```
app/
├── main.py            rotas FastAPI, filtros Jinja, tratamento de erro
├── config.py          variáveis de ambiente
├── football_api.py    cliente httpx da API
├── etl.py             JSON -> DataFrames Polars
├── data.py            Dataset + DataService (cache com TTL)
├── demo.py            temporada fictícia para rodar sem token e para os testes
├── analytics/
│   ├── league.py      análises do campeonato
│   └── team.py        análises do time
├── templates/         base, visão geral, time, parcial HTMX, erro
└── static/            app.css, app.js (tema, navegação, gráficos)
```

------------------------------------------------------------------------

## 🚀 Como rodar localmente

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
```

Crie um `.env`:

```
FOOTBALL_API_URL=https://api.football-data.org/v4/
FOOTBALL_API_TOKEN=<seu token>
```

```bash
uvicorn app.main:app --reload --port 8501
```

Abra http://localhost:8501.

**Sem token?** Rode em modo demonstração, com clubes e resultados fictícios:

```bash
DEMO_MODE=1 uvicorn app.main:app --reload --port 8501
```

Variáveis opcionais: `CACHE_TTL_SECONDS` (padrão 600), `SCORERS_LIMIT` (padrão 30), `FOOTBALL_COMPETITION` (padrão BSA).

### Docker

```bash
docker build -t brasileirao .
docker run -p 8501:8501 --env-file .env brasileirao
```

------------------------------------------------------------------------

## 🧪 Testes

Nenhum teste chama a API real: o HTTP é simulado com `respx` e os dados vêm do gerador de temporada fictícia.

```bash
pytest
```

- `tests/test_api.py`: cliente da API (token, endpoints, 429, erros HTTP, falha de conexão)
- `tests/test_etl.py`: transformação dos JSONs, nulos e tipos
- `tests/test_analytics.py`: regras das análises, consistência do relatório de todos os times, início e fim de temporada
- `tests/test_web.py`: rotas, parcial HTMX, cache, escape de HTML e página de erro

O CI roda os testes antes de gerar a imagem Docker.

------------------------------------------------------------------------

## 👨‍💻 Autor

Projeto desenvolvido por **Michael Chaves**
