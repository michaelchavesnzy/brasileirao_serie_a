"""Rotas HTTP de ponta a ponta, com a camada de dados simulada."""

import pytest
from fastapi.testclient import TestClient

from app.data import DataService
from app.football_api import FootballApiError
from app.main import app


@pytest.fixture
def cliente(servico, raw):
    chamadas = []
    app.state.dados = servico(raw, chamadas)
    with TestClient(app) as c:
        c.chamadas = chamadas
        yield c
    del app.state.dados


def test_health(cliente):
    assert cliente.get("/health").json() == {"status": "ok"}


def test_visao_geral(cliente, dataset):
    r = cliente.get("/")
    assert r.status_code == 200
    html = r.text
    assert "Classificação" in html and "Artilharia" in html
    assert 'id="dados-graficos"' in html
    lider = dataset.classificacao.row(0, named=True)
    assert f'href="/time/{lider["id_time"]}"' in html


def test_pagina_do_time_completa_e_parcial(cliente, dataset):
    time = dataset.classificacao.row(3, named=True)
    url = f"/time/{time['id_time']}"

    completa = cliente.get(url)
    assert completa.status_code == 200
    assert "<html" in completa.text and time["nome"] in completa.text
    for secao in ("Leitura rápida", "Perfil x média da liga", "Casa x fora",
                  "Contra quem pontua", "Próximo jogo", "Calendário restante", "Projeção"):
        assert secao in completa.text

    parcial = cliente.get(url, headers={"HX-Request": "true"})
    assert "<html" not in parcial.text
    assert 'class="pagina-time"' in parcial.text

    # Restauração de histórico do HTMX precisa da página inteira
    restaura = cliente.get(url, headers={"HX-Request": "true", "HX-History-Restore-Request": "true"})
    assert "<html" in restaura.text


def test_api_json_do_time(cliente, dataset):
    id_time = dataset.classificacao["id_time"][0]
    dados = cliente.get(f"/api/time/{id_time}").json()
    assert dados["perfil"]["id_time"] == id_time
    assert "radar" in dados and "projecao" in dados


def test_time_inexistente_404(cliente):
    assert cliente.get("/time/424242").status_code == 404


def test_cache_evita_chamadas_repetidas(cliente, dataset):
    for id_time in dataset.classificacao["id_time"].to_list()[:5]:
        cliente.get(f"/time/{id_time}")
    cliente.get("/")
    assert len(cliente.chamadas) == 1


def test_nomes_com_html_sao_escapados(servico, raw):
    raw["standings"]["standings"][0]["table"][0]["team"]["shortName"] = "</script><b>x"
    app.state.dados = servico(raw)
    with TestClient(app) as c:
        html = c.get("/").text
    del app.state.dados
    assert "</script><b>x" not in html
    assert "&lt;/script&gt;&lt;b&gt;x" in html


def test_erro_da_api_mostra_pagina_amigavel(settings):
    async def falha():
        raise FootballApiError("Limite de requisições da API atingido.")
    app.state.dados = DataService(settings, fetcher=falha)
    with TestClient(app) as c:
        r = c.get("/")
    del app.state.dados
    assert r.status_code == 503
    assert "Limite de requisições" in r.text
