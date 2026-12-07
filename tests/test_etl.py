"""ETL: JSON da API -> DataFrames Polars."""

import polars as pl

from app import etl


def test_classificacao_tem_20_times_ordenados(raw):
    df = etl.transform_standings(raw["standings"])
    assert df.height == 20
    assert df["posicao"].to_list() == list(range(1, 21))
    assert {"id_time", "nome", "sigla", "escudo", "pontos", "gm", "gc", "sg"} <= set(df.columns)


def test_classificacao_usa_tabela_total():
    raw = {"standings": [
        {"type": "HOME", "table": [{"position": 1, "team": {"id": 1, "shortName": "Casa"}}]},
        {"type": "TOTAL", "table": [{"position": 1, "team": {"id": 2, "shortName": "Total"}, "points": 3}]},
    ]}
    df = etl.transform_standings(raw)
    assert df["nome"].to_list() == ["Total"]


def test_partidas_converte_datas_e_mantem_nulos(raw):
    df = etl.transform_matches(raw["matches"])
    assert df.height == 380
    assert df.schema["data"] == pl.Datetime("us", "UTC")
    abertas = df.filter(pl.col("status") != "FINISHED")
    assert abertas["gols_casa"].null_count() == abertas.height


def test_partida_sem_data_nao_quebra():
    df = etl.transform_matches({"matches": [{"id": 1, "status": "SCHEDULED", "matchday": 1,
                                             "homeTeam": {"id": 1}, "awayTeam": {"id": 2}, "score": {}}]})
    assert df["data"].to_list() == [None]


def test_artilheiros_nulos_viram_zero():
    raw = {"scorers": [{"player": {"id": 1, "name": "A"}, "team": {"id": 9}, "goals": 5,
                        "assists": None, "penalties": None, "playedMatches": 4}]}
    df = etl.transform_scorers(raw)
    assert df.row(0, named=True)["assistencias"] == 0
    assert df.row(0, named=True)["penaltis"] == 0


def test_competicao(raw):
    c = etl.transform_competition(raw["competition"])
    assert c["rodada_atual"] == 11
    assert c["inicio"].startswith("2026")
