from typing import Literal

from pydantic import BaseModel, Field


class PartidaEntrada(BaseModel):
    match_id: int = Field(gt=0, description="ID da partida na StatsBomb", examples=[3869685])


class ResumoSaida(BaseModel):
    match_id: int
    placar: str
    resumo: str


class JogadorEntrada(PartidaEntrada):
    jogador: str = Field(min_length=2, description="Nome ou parte do nome", examples=["messi"])


class PerfilSaida(BaseModel):
    jogador: str
    time: str
    minutos_jogados: int
    passes: int
    passes_certos: int
    finalizacoes: int
    gols: int
    assistencias: int
    desarmes: int


class NarracaoEntrada(PartidaEntrada):
    estilo: Literal["formal", "humoristico", "tecnico"] = "formal"


class NarracaoSaida(BaseModel):
    match_id: int
    estilo: str
    narracao: str


class PerguntaEntrada(PartidaEntrada):
    pergunta: str = Field(min_length=5, examples=["Quem deu mais passes na partida?"])


class RespostaSaida(BaseModel):
    pergunta: str
    resposta: str
