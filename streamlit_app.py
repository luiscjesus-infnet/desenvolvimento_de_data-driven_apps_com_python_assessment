import streamlit as st

from app import dados, llm

st.set_page_config(page_title="Análise de Partidas", page_icon="⚽", layout="wide")
st.title("⚽ Análise de Partidas de Futebol")

match_id = st.sidebar.number_input("ID da partida (StatsBomb)", min_value=1, value=3869685, step=1)
st.sidebar.caption("Exemplos: 3869685 (final da Copa 2022), 8658 (final da Copa 2018)")

try:
    with st.spinner("Baixando dados da partida..."):
        placar = dados.placar(match_id)
        eventos = dados.eventos_principais(match_id)
        tabela = dados.estatisticas_jogadores(match_id)
except dados.PartidaNaoEncontrada as erro:
    st.error(str(erro))
    st.stop()

st.subheader(placar)


def gerar_texto(funcao, *args):
    with st.spinner("Gerando texto com o LLM..."):
        try:
            st.write(funcao(*args))
        except llm.ErroLLM as erro:
            st.error(str(erro))


aba_resumo, aba_eventos, aba_jogador = st.tabs(["Resumo e narração", "Eventos", "Jogador"])

with aba_resumo:
    if st.button("Gerar resumo"):
        gerar_texto(llm.sumarizar, match_id)

    st.divider()
    estilo = st.radio("Estilo da narração", list(llm.ESTILOS), horizontal=True,
                      format_func=lambda e: {"formal": "Formal", "humoristico": "Humorístico", "tecnico": "Técnico"}[e])
    if st.button("Gerar narração"):
        gerar_texto(llm.narrar, match_id, estilo)

with aba_eventos:
    st.dataframe(eventos, hide_index=True)

with aba_jogador:
    nome = st.selectbox("Jogador", sorted(tabela["jogador"]))
    perfil = dados.perfil_jogador(match_id, nome)
    st.markdown(f"**{perfil['jogador']}** — {perfil['time']}")
    rotulos = {"minutos_jogados": "Minutos", "passes": "Passes", "finalizacoes": "Finalizações",
               "gols": "Gols", "assistencias": "Assistências", "desarmes": "Desarmes"}
    for coluna, (chave, rotulo) in zip(st.columns(6), rotulos.items()):
        coluna.metric(rotulo, perfil[chave])
    st.json(perfil)
