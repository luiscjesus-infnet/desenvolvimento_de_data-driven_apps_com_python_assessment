import streamlit as st

from app import agente, dados, llm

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


aba_resumo, aba_eventos, aba_jogador, aba_comparar, aba_agente = st.tabs(
    ["Resumo e narração", "Eventos", "Jogador", "Comparar jogadores", "Perguntar ao agente"])

with aba_resumo:
    if st.button("Gerar resumo"):
        gerar_texto(llm.sumarizar, match_id)

    st.divider()
    estilo = st.radio("Estilo da narração", list(llm.ESTILOS), horizontal=True,
                      format_func=lambda e: {"formal": "Formal", "humoristico": "Humorístico", "tecnico": "Técnico"}[e])
    if st.button("Gerar narração"):
        gerar_texto(llm.narrar, match_id, estilo)

with aba_eventos:
    tipos = st.multiselect("Filtrar por tipo", sorted(eventos["tipo"].unique()), default=["Gol"])
    filtrados = eventos[eventos["tipo"].isin(tipos)] if tipos else eventos
    st.dataframe(filtrados, hide_index=True)

with aba_jogador:
    nome = st.selectbox("Jogador", sorted(tabela["jogador"]))
    perfil = dados.perfil_jogador(match_id, nome)
    st.markdown(f"**{perfil['jogador']}** — {perfil['time']}")
    rotulos = {"minutos_jogados": "Minutos", "passes": "Passes", "finalizacoes": "Finalizações",
               "gols": "Gols", "assistencias": "Assistências", "desarmes": "Desarmes"}
    for coluna, (chave, rotulo) in zip(st.columns(6), rotulos.items()):
        coluna.metric(rotulo, perfil[chave])
    with st.expander("Ver em JSON"):
        st.json(perfil)

    st.divider()
    estatistica = st.selectbox("Top 10 por", ["passes", "passes_certos", "finalizacoes", "desarmes", "minutos_jogados"])
    st.bar_chart(tabela.nlargest(10, estatistica).set_index("jogador")[estatistica], horizontal=True)
    st.dataframe(tabela, hide_index=True)

with aba_comparar:
    jogadores = sorted(tabela["jogador"])
    c1, c2 = st.columns(2)
    j1 = c1.selectbox("Jogador 1", jogadores, index=0)
    j2 = c2.selectbox("Jogador 2", jogadores, index=1)
    comparacao = tabela[tabela["jogador"].isin([j1, j2])].set_index("jogador").drop(columns="time").T
    st.dataframe(comparacao)
    st.bar_chart(comparacao.drop(index="minutos_jogados"), stack=False)

with aba_agente:
    st.caption("Ex: Quem deu mais passes na partida? / Qual jogador teve mais finalizações no primeiro tempo?")
    if "mensagens" not in st.session_state:
        st.session_state.mensagens = []

    for msg in st.session_state.mensagens:
        st.chat_message(msg["role"]).write(msg["content"])

    pergunta = st.chat_input("Pergunte algo sobre a partida")
    if pergunta:
        st.session_state.mensagens.append({"role": "user", "content": pergunta})
        st.chat_message("user").write(pergunta)
        with st.chat_message("assistant"), st.spinner("Pensando..."):
            try:
                resposta = agente.perguntar(match_id, pergunta)
            except llm.ErroLLM as erro:
                resposta = f"Erro: {erro}"
            st.write(resposta)
        st.session_state.mensagens.append({"role": "assistant", "content": resposta})
