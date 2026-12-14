from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.rotas import router
from app.dados import PartidaNaoEncontrada
from app.llm import ErroLLM

app = FastAPI(
    title="Análise de Partidas de Futebol",
    description="Resumo, narração e perfil de jogadores usando os dados abertos da StatsBomb.",
)
app.include_router(router)


@app.exception_handler(PartidaNaoEncontrada)
def partida_nao_encontrada(request: Request, erro: PartidaNaoEncontrada):
    return JSONResponse(status_code=404, content={"detail": str(erro)})


@app.exception_handler(ErroLLM)
def erro_llm(request: Request, erro: ErroLLM):
    return JSONResponse(status_code=503, content={"detail": str(erro)})
