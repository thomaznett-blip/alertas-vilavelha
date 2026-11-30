import streamlit as st
import pandas as pd
import requests
from datetime import datetime
from parser_incidentes import analisar_relato
from gerenciador_alertas import (
    registrar_alerta,
    listar_alertas_ativos,
    obter_estatisticas_defesa_civil,
    limpar_historico
)

st.set_page_config(
    page_title="Monitoramento Comunitário de Alagamentos - Vila Velha/ES",
    page_icon="🌊",
    layout="wide",
    initial_sidebar_state="expanded"
)

@st.cache_data(ttl=600)
def obter_dados_open_meteo_vv():
    try:
        url = (
            "https://open-meteo.com?"
            "latitude=-20.3297&longitude=-40.2925&"
            "current=temperature_2m,relative_humidity_2m,precipitation,rain,wind_speed_10m&"
            "timezone=America%2FSao_Paulo"
        )
        r = requests.get(url, timeout=5)
        if r.status_code == 200:
            return r.json().get("current", {})
    except Exception:
        pass
    return {}

st.markdown("""
    <style>
    .main-header {
        background: linear-gradient(90deg, #0f2027, #203a43, #2c5364);
        padding: 1.5rem;
        border-radius: 10px;
        color: white;
        margin-bottom: 1.2rem;
    }
    .stAlert { border-radius: 8px; }
    </style>
""", unsafe_allow_html=True)

st.markdown("""
    <div class="main-header">
        <h2>🌊 Sistema Comunitário de Alertas e Rotas Seguras — Vila Velha / ES</h2>
        <p style="margin:0; opacity:0.9;">
            Inteligência Hiperlocal: Cruzamento de relatos cidadãos com topografia real das 16 regiões e 4 bacias hidrográficas | <b>ThomasInfoTech</b>
        </p>
    </div>
""", unsafe_allow_html=True)

# Faixa de Telemetria Meteorológica (Mesma base Open-Meteo do Tempo VV)
meteo = obter_dados_open_meteo_vv()
if meteo:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("🌡️ Temperatura (Vila Velha)", f"{meteo.get('temperature_2m', '--')} °C")
    c2.metric("💧 Umidade Relativa", f"{meteo.get('relative_humidity_2m', '--')}%")
    c3.metric("🌧️ Precipitação Atual", f"{meteo.get('precipitation', 0.0)} mm")
    c4.metric("💨 Vento Local", f"{meteo.get('wind_speed_10m', '--')} km/h")
    st.caption("📡 Telemetria atmosférica integrada em tempo real via Open-Meteo (complementar às estações pluviométricas municipais).")

st.divider()

# Barra Lateral: Canal de Relato Cidadão + Modo Demonstração
with st.sidebar:
    st.header("📢 Reportar Alagamento")
    st.caption("Seu relato ajuda motoristas e equipes de resgate em um raio de 500m.")

    bairros_vv = [
        "Cobilândia", "Praia de Itaparica", "Itapuã", "Praia da Costa",
        "Glória", "Centro", "Aribiri", "Ibes", "Paul", "São Torquato",
        "Ataíde", "Coqueiral de Itaparica", "Santa Mônica", "Vale Encantado",
        "Barra do Jucu", "Ponta da Fruta"
    ]

    bairro_sel = st.selectbox("📍 Bairro / Região:", bairros_vv)
    nivel_sel = st.select_slider(
        "🌊 Nível da Água na Via:",
        options=[
            "1 - Poças leves (Passagem livre)",
            "2 - Água na calçada (Atenção)",
            "3 - Água até metade da roda (Risco moderado)",
            "4 - Água cobrindo pneu / Correnteza (Intransitável)",
            "5 - Inundação severa / Risco de resgate"
        ],
        value="3 - Água até metade da roda (Risco moderado)"
    )
    obs_texto = st.text_input("📝 Ponto de referência (opcional):", placeholder="Ex: Próximo ao canal / Av. Principal")

    if st.button("🚨 ENVIAR ALERTA AGORA", use_container_width=True, type="primary"):
        texto_completo = f"Alagamento em {bairro_sel}. Nível: {nivel_sel}. {obs_texto}"
        dados = analisar_relato(texto_completo, bairro_manual=bairro_sel)
        res = registrar_alerta(dados)
        st.success(f"✅ Protocolo registrado para **{bairro_sel}**! Cerco de 500m ativado.")
        st.rerun()

    st.divider()
    with st.expander("🎯 Modo Demonstração (Apresentação COMPDEC)"):
        st.caption("Simula 3 ocorrências simultâneas nas bacias críticas de Vila Velha para demonstração ao vivo.")
        if st.button("⚡ Simular Temporal em Vila Velha", use_container_width=True):
            cenarios = [
                ("Alagamento crítico em Cobilândia próximo ao Canal de Guaranhuns, água cobrindo roda.", "Cobilândia"),
                ("Acúmulo de água na Av. Estudante José Júlio de Souza em Praia de Itaparica, atenção.", "Praia de Itaparica"),
                ("Rua com lâmina d'água na Glória próximo ao polo comercial.", "Glória")
            ]
            for txt, b in cenarios:
                registrar_alerta(analisar_relato(txt, bairro_manual=b))
            st.rerun()

# Abas Principais
aba_mapa, aba_gestao = st.tabs(["🗺️ Mapa de Incidentes e Rotas", "📄 Defesa Civil e Gestão"])

alertas = listar_alertas_ativos()

with aba_mapa:
    st.subheader("🗺️ Mapa de Incidentes Ativos")
    if not alertas:
        st.info("✅ **Maré Baixa / Via Livre:** Nenhum ponto de alagamento ativo registrado no momento. Utilize o menu ao lado para reportar uma ocorrência.")
    else:
        df = pd.DataFrame(alertas)
        st.map(df, latitude="lat", longitude="lon", size=250, zoom=12)

        st.subheader("📋 Boletim de Vias Monitoradas (Agrupamento Haversine 200m)")
        for a in reversed(alertas):
            nivel_risco = a.get("classificacao", "ATENÇÃO")
            cor = "🔴" if "CRÍTICO" in nivel_risco or "INTRANSITÁVEL" in nivel_risco else ("🟡" if "ATENÇÃO" in nivel_risco else "🟢")
            with st.container(border=True):
                col1, col2, col3 = st.columns([3, 2, 1])
                col1.markdown(f"### {cor} {a.get('bairro', 'Vila Velha')} — `{nivel_risco}`")
                col1.write(f"**Relato:** {a.get('descricao', '')}")
                col2.write(f"**Bacia:** {a.get('bacia', 'Local')}")
                col2.write(f"**Altitude Base:** {a.get('altitude', '--')} m | **Índice Risco:** {a.get('indice_risco', '--')}")
                col3.metric("Confirmações", a.get("confirmacoes", 1))
                col3.caption(f"🕒 {a.get('timestamp', '')}")

with aba_gestao:
    st.subheader("📊 Painel Tático — Defesa Civil (COMPDEC Vila Velha)")
    stats = obter_estatisticas_defesa_civil()
    m1, m2, m3 = st.columns(3)
    m1.metric("Total de Ocorrências Ativas", stats.get("total_alertas", len(alertas)))
    m2.metric("Pontos Críticos (Vermelho)", stats.get("criticos", 0))
    m3.metric("Bairro Mais Afetado", stats.get("bairro_critico", "Nenhum"))

    if alertas:
        df_export = pd.DataFrame(alertas)
        csv = df_export.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label="📥 Exportar Relatório Oficial (CSV / Excel)",
            data=csv,
            file_name=f"relatorio_defesa_civil_vv_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
            mime="text/csv",
            type="primary"
        )

    st.divider()
    if st.button("🧹 Limpar Histórico / Encerrar Ocorrências (Tempo Firme)"):
        limpar_historico()
        st.success("Histórico limpo com sucesso! Painel zerado.")
        st.rerun()
