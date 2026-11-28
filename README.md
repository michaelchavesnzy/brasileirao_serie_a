# 📊 Campeonato Brasileiro Série A --- Dashboard Interativo

Aplicação desenvolvida com **Python + Streamlit** para acompanhamento do
Campeonato Brasileiro Série A, com foco em análise de times,
classificação, artilharia e próximos jogos.

🔗 **Acesse o projeto online:**\
👉 https://bsa.michaelhub.cloud/

------------------------------------------------------------------------

## 🎯 Objetivo do Projeto

A ideia deste projeto é construir uma aplicação simples e interativa
para:

-   Acompanhar a **classificação do campeonato**
-   Visualizar **artilharia (gols, assistências, pênaltis)**
-   Analisar um time específico:
    -   Últimos jogos
    -   Próximos jogos
    -   Desempenho recente
-   Comparar o time com o **próximo adversário**
-   Explorar dados de forma visual e intuitiva

------------------------------------------------------------------------

## ⚙️ Tecnologias Utilizadas

-   Python
-   Streamlit
-   Pandas
-   Plotly
-   API externa de dados esportivos

------------------------------------------------------------------------

## 🌐 Fonte de Dados

Os dados são consumidos da API pública:

👉 https://www.football-data.org/documentation/quickstart
👉 https://api.football-data.org/v4/ (url base)

------------------------------------------------------------------------

## 📡 Principais Endpoints Utilizados

### 📊 Classificação do Campeonato

GET /competitions/BSA/standings

### ⚽ Partidas

GET /competitions/BSA/matches

### 👤 Artilharia

GET /competitions/BSA/scorers

------------------------------------------------------------------------

## 🏗️ Arquitetura

![Diagrama de arquitetura](docs/arquitetura/arquitetura.svg)

Detalhes dos componentes, do fluxo de dados, do CI/CD e das decisões em
[docs/arquitetura](docs/arquitetura/README.md). O arquivo editável é o
[`arquitetura.excalidraw`](docs/arquitetura/arquitetura.excalidraw).

------------------------------------------------------------------------

## 🚀 Como rodar localmente

    clone o repositório do GitHub na sua máquina
    crie um ambiente virtual: python -m venv venv
    ative o ambiente virtual: venv\Scripts\activate
    instale as dependências: pip install -r requirements.txt
    execute o comando no python: streamlit run app.py

------------------------------------------------------------------------

## 👨‍💻 Autor

Projeto desenvolvido por **Michael Chaves**
