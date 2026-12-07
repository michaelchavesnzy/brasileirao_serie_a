"""Regras das análises do campeonato e do time."""

from datetime import datetime, timezone

import polars as pl
import pytest

from app.analytics import league
from app.analytics.team import _sequencias, metricas_todos, relatorio_time
from app.data import montar_dataset
from app.demo import gerar_temporada


def _partidas(linhas):
    """Monta partidas a partir de (rodada, casa, fora, gols_casa, gols_fora|None)."""
    dados = []
    for i, (rodada, casa, fora, gc, gf) in enumerate(linhas):
        fin = gc is not None
        dados.append({
            "id_partida": i, "status": "FINISHED" if fin else "TIMED", "rodada": rodada,
            "data": datetime(2026, 4, rodada, tzinfo=timezone.utc), "id_casa": casa, "id_fora": fora,
            "gols_casa": gc, "gols_fora": gf,
            "vencedor": None if not fin else "HOME_TEAM" if gc > gf else "AWAY_TEAM" if gf > gc else "DRAW",
        })
    from app.etl import SCHEMA_PARTIDAS
    return pl.DataFrame(dados, schema=SCHEMA_PARTIDAS)


@pytest.mark.parametrize("pos,chave", [(1, "liberta"), (4, "liberta"), (5, "pre"), (6, "pre"),
                                       (7, "sula"), (12, "sula"), (13, "meio"), (16, "meio"),
                                       (17, "z4"), (20, "z4")])
def test_zona(pos, chave):
    assert league.zona(pos)["chave"] == chave


def test_jogos_por_time_duplica_e_pontua():
    jogos = league.jogos_por_time(_partidas([(1, 1, 2, 2, 0), (2, 2, 1, 1, 1), (3, 1, 2, None, None)]))
    assert jogos.height == 6
    t1 = jogos.filter(pl.col("id_time") == 1).sort("rodada")
    assert t1["resultado"].to_list() == ["V", "E", None]
    assert t1["pontos"].to_list() == [3, 1, 0]
    assert t1["mando"].to_list() == ["casa", "fora", "casa"]
    assert t1["finalizado"].to_list() == [True, True, False]


def test_evolucao_bate_com_classificacao(dataset):
    evol = league.evolucao_classificacao(dataset.jogos, dataset.classificacao["id_time"].to_list())
    ultima = evol.filter(pl.col("rodada") == evol["rodada"].max())
    pontos_api = dict(zip(dataset.classificacao["id_time"], dataset.classificacao["pontos"]))
    assert dict(zip(ultima["id_time"], ultima["pontos"])) == pontos_api
    assert sorted(ultima["posicao"].to_list()) == list(range(1, 21))


def test_resumo_liga_percentuais_somam_100(dataset):
    r = league.resumo_liga(dataset.partidas)
    assert r["jogos"] == 100
    assert r["mandante"] + r["empate"] + r["visitante"] == pytest.approx(100, abs=0.2)


def test_tabela_mando_so_conta_jogos_em_casa(dataset):
    tabela = league.tabela_mando(dataset.classificacao, dataset.jogos, "casa")
    assert sum(t["j"] for t in tabela) == 100  # cada jogo tem exatamente um mandante
    assert tabela[0]["pos"] == 1


@pytest.mark.parametrize("res,esperado", [
    (["V", "V", "D", "V", "V", "V"], {"atual": "3 vitórias", "vitorias": 3, "invicta": 3, "sem_vencer": 1}),
    (["E", "D", "E", "V"], {"atual": "1 vitória", "vitorias": 1, "invicta": 2, "sem_vencer": 3}),
    ([], {"atual": "—", "vitorias": 0, "invicta": 0, "sem_vencer": 0}),
])
def test_sequencias(res, esperado):
    seq = _sequencias(res)
    for k, v in esperado.items():
        assert seq[k] == v


def test_metricas_rankings(dataset):
    m = metricas_todos(dataset.jogos, dataset.classificacao)
    assert m.height == 20
    melhor_ataque = m.sort("gm_j", descending=True).row(0, named=True)
    assert melhor_ataque["rank_gm_j"] == 1
    melhor_defesa = m.sort("gc_j").row(0, named=True)
    assert melhor_defesa["rank_gc_j"] == 1


def test_relatorio_de_todos_os_times_e_consistente(dataset):
    for id_time in dataset.classificacao["id_time"].to_list():
        r = relatorio_time(dataset, id_time)
        p = r["perfil"]
        cf = r["casa_fora"]
        assert cf["casa"]["j"] + cf["fora"]["j"] == p["jogos"]
        assert cf["casa"]["pts"] + cf["fora"]["pts"] == p["pontos"]
        assert sum(f["j"] for f in r["faixas"]) == p["jogos"]
        assert r["evolucao"]["pontos"][-1] == p["pontos"]
        assert len(r["calendario"]["jogos"]) == 38 - p["jogos"]
        assert r["projecao"]["maximo"] == p["pontos"] + 3 * r["calendario"]["restantes"]
        assert len(r["radar"]["time"]) == 6 and all(0 <= v <= 100 for v in r["radar"]["time"])
        assert r["insights"], "sempre há pelo menos um destaque"


def test_proximo_adversario(dataset):
    id_time = dataset.classificacao["id_time"][0]
    r = relatorio_time(dataset, id_time)
    px = r["proximo"]
    assert px["jogo"]["rodada"] == 11
    assert px["adversario"]["id_time"] != id_time
    posicao = next(c for c in px["comparativo"] if c["rotulo"] == "Posição")
    # O líder tem a melhor posição: vantagem e barra maior, mesmo com número menor
    assert posicao["vantagem"] == "time"
    assert posicao["barra_time"] > posicao["barra_adv"]


def test_time_inexistente(dataset):
    assert relatorio_time(dataset, 999999) is None


def test_inicio_de_temporada_sem_jogos():
    ds = montar_dataset(gerar_temporada(seed=1, rodadas_jogadas=0))
    r = relatorio_time(ds, ds.classificacao["id_time"][0])
    assert r["evolucao"]["rodadas"] == []
    assert r["sequencias"]["atual"] == "—"
    assert r["calendario"]["restantes"] == 38
    assert r["ultimos"] == []


def test_fim_de_temporada_sem_proximos_jogos():
    ds = montar_dataset(gerar_temporada(seed=1, rodadas_jogadas=38))
    r = relatorio_time(ds, ds.classificacao["id_time"][5])
    assert r["proximo"] is None
    assert r["calendario"]["restantes"] == 0
    assert r["projecao"]["ritmo_temporada"] == r["perfil"]["pontos"]
