import os

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from app import dados


class ErroLLM(Exception):
    pass


def criar_llm(temperatura: float = 0.3) -> ChatOpenAI:
    chave = os.environ.get("GROQ_API_KEY")
    if not chave:
        raise ErroLLM("A variável de ambiente GROQ_API_KEY não foi configurada.")
    return ChatOpenAI(
        model="openai/gpt-oss-20b",
        api_key=chave,
        base_url="https://api.groq.com/openai/v1",
        temperature=temperatura,
        timeout=60,
        max_retries=2,
    )


def texto_da_partida(match_id: int) -> str:
    """Transforma os dados da partida em texto para mandar ao modelo."""
    texto = f"Placar final: {dados.placar(match_id)}\n\nEventos principais:\n"
    for _, e in dados.eventos_principais(match_id).iterrows():
        texto += f"- {e.minuto}' {e.tipo}: {e.jogador} ({e.time}) {e.detalhe}\n"
    return texto


def _gerar(prompt, entrada: dict, temperatura: float) -> str:
    cadeia = prompt | criar_llm(temperatura) | StrOutputParser()
    try:
        resposta = cadeia.invoke(entrada)
    except Exception as erro:
        raise ErroLLM(f"Não foi possível gerar o texto agora ({erro}).")
    if not resposta.strip():
        raise ErroLLM("O modelo devolveu uma resposta vazia. Tente novamente.")
    return resposta.strip()


PROMPT_RESUMO = ChatPromptTemplate.from_messages([
    ("system",
     "Você é um jornalista esportivo. Escreva um resumo curto da partida, com no máximo 5 frases, "
     "usando SOMENTE os dados recebidos.\n"
     "Regras:\n"
     "- Comece pelo resultado (quem venceu e o placar, ou empate).\n"
     "- Cite os autores dos gols e das assistências.\n"
     "- Mencione cartões vermelhos e a disputa de pênaltis, se houver.\n"
     "- Não invente lances, nomes ou números.\n"
     "- Português do Brasil, texto corrido, sem listas.\n\n"
     "Exemplo do formato esperado:\n"
     "\"O time A venceu o time B por 3 a 1. Os destaques foram os gols de João e Lucas, "
     "além de uma assistência de Ana.\""),
    ("human", "{dados}"),
])


def sumarizar(match_id: int) -> str:
    return _gerar(PROMPT_RESUMO, {"dados": texto_da_partida(match_id)}, 0.3)
