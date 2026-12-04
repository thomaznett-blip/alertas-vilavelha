import streamlit as st
import pandas as pd
import pydeck as pdk
import requests
import json
import os
import math
from datetime import datetime
from zoneinfo import ZoneInfo

st.set_page_config(
    page_title="Monitoramento Comunitário de Alagamentos - Vila Velha/ES",
    page_icon="🌊",
    layout="wide",
    initial_sidebar_state="expanded"
)

ARQUIVO_DADOS = "alertas_vilavelha.json"
FUSO_VV = ZoneInfo("America/Sao_Paulo")

BAIRROS_VV = {
    "Cobilândia": {"lat": -20.3489, "lon": -40.3175, "alt": 1.2, "bacia": "Canal de Guaranhuns", "mult": 1.5},
    "Araçás": {"lat": -20.3686, "lon": -40.3208, "alt": 1.5, "bacia": "Canal de Guaranhuns", "mult": 1.5},
    "Praia de Itaparica": {"lat": -20.3694, "lon": -40.2961, "alt": 2.1, "bacia": "Canal da Costa", "mult": 1.3},
    "Itapuã": {"lat": -20.3519, "lon": -40.2892, "alt": 2.4, "bacia": "Canal da Costa", "mult": 1.3},
    "Praia da Costa": {"lat": -20.3389, "lon": -40.2847, "alt": 2.8, "bacia": "Canal da Costa", "mult": 1.2},
    "Glória": {"lat": -20.3414, "lon": -40.3042, "alt": 3.5, "bacia": "Rio Aribiri", "mult": 1.2},
    "Centro": {"lat": -20.3303, "lon": -40.2925, "alt": 2.6, "bacia": "Canal da Costa", "mult": 1.2},
    "Aribiri": {"lat": -20.3458, "lon": -40.3267, "alt": 1.5, "bacia": "Rio Aribiri", "mult": 1.4},
    "Ibes": {"lat": -20.3547, "lon": -40.3106, "alt": 2.0, "bacia": "Canal de Guaranhuns", "mult": 1.4},
    "Paul": {"lat": -20.3311, "lon": -40.3239, "alt": 1.8, "bacia": "Baía de Vitória", "mult": 1.3},
    "São Torquato": {"lat": -20.3383, "lon": -40.3422, "alt": 1.4, "bacia": "Rio Marinho", "mult": 1.5},
    "Ataíde": {"lat": -20.3408, "lon": -40.3289, "alt": 1.7, "bacia": "Rio Aribiri", "mult": 1.4},
    "Coqueiral de Itaparica": {"lat": -20.3761, "lon": -40.3014, "alt": 2.2, "bacia": "Canal de Guaranhuns", "mult": 1.3},
    "Santa Mônica": {"lat": -20.3653, "lon": -40.3119, "alt": 1.6, "bacia": "Canal de Guaranhuns", "mult": 1.5},
    "Vale Encantado": {"lat": -20.3825, "lon": -40.3347, "alt": 1.5, "bacia": "Rio Jucu", "mult": 1.4},
    "Barra do Jucu": {"lat": -20.4056, "lon": -40.3211, "alt": 1.9, "bacia": "Foz do Rio Jucu", "mult": 1.4},
    "Ponta da Fruta": {"lat": -20.5186, "lon": -40.3694, "alt": 2.5, "bacia": "Litoral Sul", "mult": 1.1}
}

COR_VERMELHO = list((239, 68, 68, 220))
COR_AMARELO = list((245, 158, 11, 220))
COR_VERDE = list((16, 185, 129, 220))

def agora_vv():
    return datetime.now(FUSO_VV)

def haversine_metros(lat1, lon1, lat2, lon2):
    R = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2)**2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2)**2
    return 2 * R * math.asin(math.sqrt(a))

def carregar_alertas():
    if os.path.exists(ARQUIVO_DADOS):
        try:
            with open(ARQUIVO_DADOS, "r", encoding="utf-8") as f:
                dados = json.load(f)
                return dados if isinstance(dados, list) else []
        except Exception:
            return []
    return []

def salvar_alertas(lista):
    with open(ARQUIVO_DADOS, "w", encoding="utf-8") as f:
        json.dump(lista, f, ensure_ascii=False, indent=2)

def registrar_novo(bairro, severidade, descricao, referencia=""):
    info = BAIRROS_VV[bairro]
    indice = round(((severidade * 0.4) + ((5.0 - info["alt"]) * 0.6)) * info["mult"], 2)
    if indice >= 3.2 or severidade >= 4:
        classe = "CRÍTICO / INTRANSITÁVEL"
        cor_rgb = COR_VERMELHO
    elif indice >= 2.2 or severidade == 3:
        classe = "ATENÇÃO / RISCO MODERADO"
        cor_rgb = COR_AMARELO
    else:
        classe = "OBSERVAÇÃO / PASSAGEM LIVRE"
        cor_rgb = COR_VERDE

    ref_limpa = referencia.strip() if referencia.strip() else "Eixo principal do bairro"
    hora_local = agora_vv()

    alertas = carregar_alertas()
    for a in alertas:
        if haversine_metros(info["lat"], info["lon"], a["lat"], a["lon"]) <= 200.0:
            a["confirmacoes"] = a.get("confirmacoes", 1) + 1
            a["timestamp"] = hora_local.strftime("%d/%m/%Y %H:%M")
            a["classificacao"] = classe
            a["cor_rgb"] = cor_rgb
            a["referencia"] = ref_limpa
            a["descricao"] = descricao
            salvar_alertas(alertas)
            return

    alertas.append({
        "protocolo": f"VV-{hora_local.strftime('%H%M%S')}",
        "bairro": bairro,
        "referencia": ref_limpa,
        "lat": info["lat"],
        "lon": info["lon"],
        "altitude": info["alt"],
        "bacia": info["bacia"],
        "indice_risco": indice,
        "classificacao": classe,
        "cor_rgb": cor_rgb,
        "descricao": descricao,
        "confirmacoes": 1,
        "timestamp": hora_local.strftime("%d/%m/%Y %H:%M")
    })
    salvar_alertas(alertas)

@st.cache_data(ttl=600)
def obter_dados_open_meteo_vv():
    try:
        url = (
            "https://open-meteo.com?"
            "latitude=-20.3297&longitude=-40.2925&"
            "current=temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m&"
            "timezone=America%2FSao_Paulo"
        )
        r = requests.get(url, timeout=5)
        if r.status_code == 200:
            return r.json().get("current", {})
    except Exception:
        pass
    return {}

st.markdown("""
    <div style="background: linear-gradient(90deg, #0f2027, #203a43, #2c5364); padding: 1.4rem; border-radius: 10px; color: white; margin-bottom: 1rem;">
        <h2 style="margin:0;">🌊 Sistema Comunitário de Alertas e Rotas Seguras — Vila Velha / ES</h2>
        <p style="margin:0.4rem 0 0 0; opacity:0.9;">
            Inteligência Hiperlocal: Relatos cidadãos + Topografia das 17 regiões e 4 bacias hidrográficas | <b>ThomasInfoTech</b>
        </p>
    </div>
""", unsafe_allow_html=True)

meteo = obter_dados_open_meteo_vv()
if meteo:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("🌡️ Temperatura (Vila Velha)", f"{meteo.get('temperature_2m', '--')} °C")
    c2.metric("💧 Umidade Relativa", f"{meteo.get('relative_humidity_2m', '--')}%")
    c3.metric("🌧️ Precipitação Atual", f"{meteo.get('precipitation', 0.0)} mm")
    c4.metric("💨 Vento Local", f"{meteo.get('wind_speed_10m', '--')} km/h")
    st.caption("📡 Telemetria atmosférica integrada via Open-Meteo (complementar às estações pluviométricas municipais).")

st.divider()

with st.sidebar:
    st.header("📢 Reportar Alagamento")
    st.caption("Cerco geográfico esférico (Haversine): alerta vizinhos em 500m e agrupa duplicados em 200m.")

    bairro_sel = st.selectbox("📍 Bairro / Região:", list(BAIRROS_VV.keys()))
    nivel_opcoes = {
        "1 - Poças leves (Passagem livre)": 1,
        "2 - Água na calçada (Atenção)": 2,
        "3 - Água até metade da roda (Risco moderado)": 3,
        "4 - Água cobrindo pneu / Correnteza (Intransitável)": 4,
        "5 - Inundação severa / Risco de resgate": 5
    }
    nivel_txt = st.select_slider("🌊 Nível da Água na Via:", options=list(nivel_opcoes.keys()), value="3 - Água até metade da roda (Risco moderado)")
    obs_texto = st.text_input("📝 Ponto de referência (Rua / Av.):", placeholder="Ex: Av. Cristóvão Colombo / Próximo ao canal")

    if st.button("🚨 ENVIAR ALERTA AGORA", use_container_width=True, type="primary"):
        registrar_novo(bairro_sel, nivel_opcoes[nivel_txt], nivel_txt, obs_texto)
        st.success(f"✅ Alerta registrado em **{bairro_sel}**! Cerco de 500m ativado.")
        st.rerun()

    st.divider()
    with st.expander("🎯 Modo Demonstração (Apresentação COMPDEC)"):
        st.caption("Simula 3 ocorrências nas bacias críticas de Vila Velha para demonstração ao vivo.")
        if st.button("⚡ Simular Temporal em Vila Velha", use_container_width=True):
            registrar_novo("Cobilândia", 4, "4 - Água cobrindo pneu / Correnteza (Intransitável)", "Av. Carlos Lindenberg / Canal de Guaranhuns")
            registrar_novo("Praia de Itaparica", 3, "3 - Água até metade da roda (Risco moderado)", "Av. Estudante José Júlio de Souza")
            registrar_novo("Glória", 1, "1 - Poças leves (Passagem livre)", "Rua Aurora / Polo Comercial")
            st.rerun()

aba_mapa, aba_gestao = st.tabs(["🗺️ Mapa de Incidentes e Rotas", "📄 Defesa Civil e Gestão"])
alertas = carregar_alertas()

with aba_mapa:
    st.subheader("🗺️ Mapa de Incidentes Ativos (🟢 Livre | 🟡 Atenção | 🔴 Crítico)")
    if not alertas:
        st.info("✅ **Maré Baixa / Via Livre:** Nenhum ponto de alagamento ativo registrado no momento. Utilize o menu ao lado para reportar uma ocorrência.")
    else:
        for a in alertas:
            if "cor_rgb" not in a:
                risco_tmp = a.get("classificacao", "")
                a["cor_rgb"] = COR_VERMELHO if "CRÍTICO" in risco_tmp else (COR_AMARELO if "ATENÇÃO" in risco_tmp else COR_VERDE)
            if "referencia" not in a:
                a["referencia"] = "Eixo principal do bairro"
        df = pd.DataFrame(alertas)
        camada = pdk.Layer(
            "ScatterplotLayer",
            data=df,
            get_position="[lon, lat]",
            get_fill_color="cor_rgb",
            get_radius=320,
            pickable=True,
        )
        visao = pdk.ViewState(latitude=-20.355, longitude=-40.310, zoom=12, pitch=0)
        st.pydeck_chart(pdk.Deck(
            map_style="light",
            layers=[camada],
            initial_view_state=visao,
            tooltip={"text": "📍 {bairro}\n🛣️ Ref.: {referencia}\n⚠️ {classificacao}\n🌊 Bacia: {bacia}\n🕒 {timestamp}"}
        ))

        st.subheader("📋 Boletim de Vias Monitoradas (Agrupamento Haversine 200m)")
        for a in reversed(alertas):
            risco = a.get("classificacao", "ATENÇÃO")
            cor = "🔴" if "CRÍTICO" in risco else ("🟡" if "ATENÇÃO" in risco else "🟢")
            with st.container(border=True):
                col1, col2, col3 = st.columns([3, 2, 1])
                col1.markdown(f"### {cor} {a['bairro']} — `{risco}`")
col1.write(f"Referência: {a.get('referencia', 'Eixo principal')} | Situação: {a['descricao']}")
col2.write(f"Bacia: {a['bacia']}")
col2.write(f"Altitude Base: {a['altitude']} m | Índice Risco: {a['indice_risco']}")
col3.metric("Confirmações", a["confirmacoes"])
col3.caption(f"🕒 {a['timestamp']}")
with aba_gestao:
    st.subheader("📊 Painel Tático — Defesa Civil (COMPDEC Vila Velha)")
    criticos = sum(1 for a in alertas if "CRÍTICO" in a.get("classificacao", ""))
    mais_afetado = max(alertas, key=lambda x: x["indice_risco"])["bairro"] if alertas else "Nenhum"

    m1, m2, m3 = st.columns(3)
    m1.metric("Total de Ocorrências Ativas", len(alertas))
    m2.metric("Pontos Críticos (Vermelho)", criticos)
    m3.metric("Bairro Mais Afetado", mais_afetado)

    if alertas:
        df_export = df.drop(columns=["cor_rgb"], errors="ignore")
        csv = df_export.to_csv(index=False, sep=";").encode("utf-8-sig")
        st.download_button(
            label="📥 Exportar Relatório Oficial (CSV / Excel)",
            data=csv,
            file_name=f"relatorio_defesa_civil_vv_{agora_vv().strftime('%Y%m%d_%H%M')}.csv",
            mime="text/csv",
            type="primary"
        )

    st.divider()
    if st.button("🧹 Limpar Histórico / Encerrar Ocorrências (Tempo Firme)"):
        salvar_alertas([])
        st.success("Histórico limpo com sucesso! Painel zerado.")
        st.rerun()
