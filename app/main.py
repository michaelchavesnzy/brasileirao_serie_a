"""Aplicação web (FastAPI + Jinja2 + HTMX)."""

from __future__ import annotations

import json
from contextlib import asynccontextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from markupsafe import Markup

from app.analytics import league
from app.analytics.team import relatorio_time
from app.config import get_settings
from app.data import DataService, Dataset
from app.football_api import FootballApiError

BASE = Path(__file__).parent
FUSO = ZoneInfo("America/Sao_Paulo")
DIAS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]

templates = Jinja2Templates(directory=BASE / "templates")


def _data_br(valor: Any, com_hora: bool = True) -> str:
    if valor is None:
        return "a definir"
    if isinstance(valor, str):
        valor = date.fromisoformat(valor[:10])
    if isinstance(valor, datetime):
        local = valor.astimezone(FUSO)
        texto = f"{DIAS[local.weekday()]}, {local:%d/%m}"
        return f"{texto} · {local:%H:%M}" if com_hora else texto
    return f"{valor:%d/%m/%Y}"


def _json_padrao(obj: Any) -> Any:
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    raise TypeError(type(obj))


templates.env.filters["data_br"] = _data_br
def _json_script(valor: Any) -> Markup:
    """JSON seguro para colocar dentro de <script type="application/json">."""
    texto = json.dumps(valor, default=_json_padrao, ensure_ascii=False)
    texto = texto.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return Markup(texto)


templates.env.filters["tojson_safe"] = _json_script
templates.env.filters["sinal"] = lambda v: f"+{v}" if isinstance(v, (int, float)) and v > 0 else f"{v}"


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not hasattr(app.state, "dados"):
        app.state.dados = DataService(get_settings())
    yield


app = FastAPI(title="Brasileirão Série A · Análises", lifespan=lifespan, docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")


async def _dataset(request: Request) -> Dataset:
    return await request.app.state.dados.get()


def _contexto(ds: Dataset, **extra: Any) -> dict[str, Any]:
    return {"competicao": ds.competicao, "times": ds.times, "demo": ds.demo,
            "atualizado_em": ds.atualizado_em, **extra}


@app.exception_handler(FootballApiError)
async def erro_api(request: Request, exc: FootballApiError):
    return templates.TemplateResponse(
        request, "erro.html", {"mensagem": str(exc), "times": [], "competicao": None}, status_code=503
    )


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
async def visao_geral(request: Request):
    ds = await _dataset(request)
    ids = ds.classificacao["id_time"].to_list()
    evol = league.evolucao_classificacao(ds.jogos, ids)
    nomes = dict(zip(ids, ds.classificacao["sigla"].to_list()))
    corrida = [
        {"sigla": nomes[i], "pontos": evol.filter(evol["id_time"] == i).sort("rodada")["pontos"].to_list()}
        for i in ids[:6]
    ]
    ctx = _contexto(
        ds,
        pagina="geral",
        tabela=league.classificacao_enriquecida(ds.classificacao, ds.jogos),
        resumo=league.resumo_liga(ds.partidas),
        artilheiros=ds.artilheiros.head(10).join(
            ds.classificacao.select("id_time", "nome", "sigla", "escudo"), on="id_time", how="left"
        ).to_dicts(),
        graficos={
            "ataque_defesa": league.ataque_defesa(ds.classificacao),
            "gols_rodada": league.gols_por_rodada(ds.partidas),
            "placares": league.placares_frequentes(ds.partidas, 8),
            "corrida": {"rodadas": sorted(set(evol["rodada"].to_list())), "series": corrida},
        },
        mandante=league.tabela_mando(ds.classificacao, ds.jogos, "casa")[:5],
        visitante=league.tabela_mando(ds.classificacao, ds.jogos, "fora")[:5],
    )
    return templates.TemplateResponse(request, "geral.html", ctx)


@app.get("/time/{id_time}", response_class=HTMLResponse)
async def pagina_time(request: Request, id_time: int):
    ds = await _dataset(request)
    rel = relatorio_time(ds, id_time)
    if rel is None:
        raise HTTPException(404, "Time não encontrado")
    ctx = _contexto(ds, pagina="time", r=rel)
    # Com HTMX, devolve só o conteúdo principal (troca sem recarregar a página)
    parcial = request.headers.get("HX-Request") and not request.headers.get("HX-History-Restore-Request")
    nome = "partials/time_conteudo.html" if parcial else "time.html"
    return templates.TemplateResponse(request, nome, ctx)


@app.get("/api/time/{id_time}")
async def api_time(request: Request, id_time: int):
    ds = await _dataset(request)
    rel = relatorio_time(ds, id_time)
    if rel is None:
        raise HTTPException(404, "Time não encontrado")
    return JSONResponse(json.loads(json.dumps(rel, default=_json_padrao)))
