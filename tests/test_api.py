"""Cliente da API: headers, paralelismo e tratamento de erros (HTTP simulado com respx)."""

import asyncio

import httpx
import pytest
import respx

from app.config import Settings
from app.football_api import FootballApi, FootballApiError

BASE = "https://api.example.test/v4/"


def _rodar(coro):
    return asyncio.run(coro)


def test_sem_variaveis_gera_erro_claro():
    with pytest.raises(FootballApiError, match="não configuradas"):
        FootballApi(Settings(api_url=None, api_token=None))


@respx.mock
def test_fetch_all_busca_os_quatro_endpoints_com_token(settings, raw):
    rotas = {
        "competition": respx.get(f"{BASE}competitions/BSA").respond(json=raw["competition"]),
        "standings": respx.get(f"{BASE}competitions/BSA/standings").respond(json=raw["standings"]),
        "matches": respx.get(f"{BASE}competitions/BSA/matches").respond(json=raw["matches"]),
        "scorers": respx.get(f"{BASE}competitions/BSA/scorers").respond(json=raw["scorers"]),
    }
    dados = _rodar(FootballApi(settings).fetch_all())

    assert set(dados) == set(rotas)
    for rota in rotas.values():
        assert rota.call_count == 1
        assert rota.calls.last.request.headers["X-Auth-Token"] == "token-de-teste"
    assert rotas["scorers"].calls.last.request.url.params["limit"] == "30"


@respx.mock
def test_limite_429_vira_mensagem_amigavel(settings):
    respx.get(url__startswith=BASE).respond(429, json={"message": "You reached your request limit."})
    with pytest.raises(FootballApiError, match="Limite de requisições"):
        _rodar(FootballApi(settings).fetch_all())


@respx.mock
def test_erro_http_mostra_status(settings):
    respx.get(url__startswith=BASE).respond(500, text="Internal Server Error")
    with pytest.raises(FootballApiError, match="500"):
        _rodar(FootballApi(settings).fetch_all())


@respx.mock
def test_falha_de_conexao(settings):
    respx.get(url__startswith=BASE).mock(side_effect=httpx.ConnectTimeout("timeout"))
    with pytest.raises(FootballApiError, match="Falha ao conectar"):
        _rodar(FootballApi(settings).fetch_all())
