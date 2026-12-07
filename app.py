import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as patches

# 1. Configuração da Página
st.set_page_config(page_title="Calculadora ResMat Naval", layout="wide", initial_sidebar_state="expanded")
st.title("⚓ Calculadora Estrutural - Resistência dos Materiais I")
st.markdown("Análise Estática e Diagramas de Esforços Internos Contínuos - FCEE / UERJ")

# Controle de estado para o Modo Estudo (esconde resultados por padrão)
if "mostrar_resultados" not in st.session_state:
    st.session_state.mostrar_resultados = False

def ocultar_resultados():
    st.session_state.mostrar_resultados = False

def alternar_resultados():
    st.session_state.mostrar_resultados = not st.session_state.mostrar_resultados

def fmt_num(val):
    """Formata números sem zeros desnecessários (ex: 6.00 -> 6, 3.45 -> 3.45)."""
    return f"{val:.2f}".rstrip("0").rstrip(".")

# 2. Layout Principal
col_input, col_plot = st.columns([1.2, 2])

with col_input:
    st.subheader("1. Configuração da Viga e Apoios")
    vao = st.number_input(
        "Comprimento Total da Viga L (m)",
        min_value=1.0,
        value=26.0,
        step=1.0,
        on_change=ocultar_resultados
    )
    
    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown("**Apoio A (Esquerda)**")
        pos_a_in = st.number_input(
            "Posição X do Apoio A",
            value=0.0,
            step=1.0,
            on_change=ocultar_resultados
        )
        vinculo_a = st.selectbox(
            "Vínculo em A",
            ["Pino (2º Grau)", "Rolete (1º Grau)"],
            on_change=ocultar_resultados
        )
    
    with col_b:
        st.markdown("**Apoio B (Direita)**")
        pos_b_in = st.number_input(
            "Posição X do Apoio B",
            value=float(vao),
            step=1.0,
            on_change=ocultar_resultados
        )
        vinculo_b = "Rolete (1º Grau)" if vinculo_a == "Pino (2º Grau)" else "Pino (2º Grau)"
        st.info(f"Vínculo em B: {vinculo_b}")

    pos_a = min(pos_a_in, pos_b_in)
    pos_b = max(pos_a_in, pos_b_in)
    if pos_a_in > pos_b_in:
        st.warning("⚠️ As posições foram invertidas automaticamente para garantir que A fique à esquerda de B.")

    pino_em_a = (vinculo_a == "Pino (2º Grau)")

    st.subheader("2. Matriz de Cargas Aplicadas")
    st.markdown("Na tabela, use **`+` para CIMA (↑)** e **`-` para BAIXO (↓)**. No diagrama, o sentido é mostrado pelas setas.")
    
    num_linhas = 20
    tipos = ["Pontual", "Distribuída", "Inclinada", "Momento"] + [None] * (num_linhas - 4)
    forcas = [6.0, -2.0, -4.0, 3.0] + [None] * (num_linhas - 4)
    pos = [10.0, 12.0, 5.0, 2.0] + [None] * (num_linhas - 4)
    params = [0.0, 4.0, 60.0, 0.0] + [None] * (num_linhas - 4)
    opcoes = ["N/A", "N/A", "Esquerda", "Horário"] + ["N/A"] * (num_linhas - 4)

    dados_iniciais = pd.DataFrame({
        "Tipo": tipos,
        "Força (kN/kNm)": forcas,
        "Posição X (m)": pos,
        "Parâmetro (m ou °)": params,
        "Opções (Dir/Sentido)": opcoes
    })

    df_cargas = st.data_editor(
        dados_iniciais,
        num_rows="dynamic",
        on_change=ocultar_resultados,
        column_config={
            "Tipo": st.column_config.SelectboxColumn(
                "Tipo de Carga",
                options=["Pontual", "Distribuída", "Inclinada", "Momento"],
                required=True
            ),
            "Força (kN/kNm)": st.column_config.NumberColumn(
                "Intensidade (+ Cima / - Baixo)",
                format="%.2f"
            ),
            "Posição X (m)": st.column_config.NumberColumn(
                "Pos. X (m)",
                min_value=0.0
            ),
            "Parâmetro (m ou °)": st.column_config.NumberColumn(
                "Extensão(m) / Ângulo(°)",
                format="%.2f"
            ),
            "Opções (Dir/Sentido)": st.column_config.SelectboxColumn(
                "Direção / Sentido",
                options=["N/A", "Direita", "Esquerda", "Horário", "Anti-horário"],
                default="N/A"
            )
        },
        use_container_width=True,
        hide_index=True
    )

# 2.5 PRÉ-PROCESSAMENTO DAS CARGAS
cargas = []
for index, row in df_cargas.iterrows():
    tipo = row.get("Tipo")
    if pd.isna(tipo) or tipo is None or tipo == "":
        continue
        
    try:
        forca_val = row.get("Força (kN/kNm)")
        if pd.isna(forca_val):
            continue
        forca_raw = float(forca_val)
    except (ValueError, TypeError):
        continue
        
    if forca_raw == 0 and tipo != "Momento":
        continue
    
    pos_val = row.get("Posição X (m)")
    pos = float(pos_val) if pd.notna(pos_val) else 0.0
    
    param_val = row.get("Parâmetro (m ou °)")
    param = float(param_val) if pd.notna(param_val) else 0.0
    
    opcoes = row.get("Opções (Dir/Sentido)")
    if pd.isna(opcoes):
        opcoes = "N/A"

    if tipo == "Momento":
        if opcoes == "Horário":
            forca = abs(forca_raw)
        elif opcoes == "Anti-horário":
            forca = -abs(forca_raw)
        else:
            forca = forca_raw
    else:
        forca = forca_raw  # (+) para cima, (-) para baixo

    cargas.append({"tipo":
