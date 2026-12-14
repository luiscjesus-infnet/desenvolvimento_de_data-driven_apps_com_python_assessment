from fastapi import APIRouter, HTTPException

from app import agente, dados, llm
from app.api.schemas import (JogadorEntrada, NarracaoEntrada, NarracaoSaida, PartidaEntrada,
                             PerfilSaida, PerguntaEntrada, RespostaSaida, ResumoSaida)

router = APIRouter()


@router.post("/match_summary", response_model=ResumoSaida, summary="Resumo da partida gerado pelo LLM")
def match_summary(entrada: PartidaEntrada):
    resumo = llm.sumarizar(entrada.match_id)
    return ResumoSaida(match_id=entrada.match_id, placar=dados.placar(entrada.match_id), resumo=resumo)


@router.post("/player_profile", response_model=PerfilSaida, summary="Estatísticas de um jogador na partida")
def player_profile(entrada: JogadorEntrada):
    perfil = dados.perfil_jogador(entrada.match_id, entrada.jogador)
    if perfil is None:
        raise HTTPException(status_code=404, detail=f"Jogador '{entrada.jogador}' não encontrado na partida.")
    return perfil


@router.post("/narration", response_model=NarracaoSaida, summary="Narração no estilo escolhido")
def narration(entrada: NarracaoEntrada):
    texto = llm.narrar(entrada.match_id, entrada.estilo)
    return NarracaoSaida(match_id=entrada.match_id, estilo=entrada.estilo, narracao=texto)


@router.post("/ask", response_model=RespostaSaida, summary="Pergunta livre respondida pelo agente")
def ask(entrada: PerguntaEntrada):
    resposta = agente.perguntar(entrada.match_id, entrada.pergunta)
    return RespostaSaida(pergunta=entrada.pergunta, resposta=resposta)
