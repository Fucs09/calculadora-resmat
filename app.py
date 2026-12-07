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
    st.markdown("Convenção vertical: **`+` Força para CIMA (↑)** | **`-` Força para BAIXO (↓)**. Para Momentos, informe o valor e escolha o sentido.")
    
    # Criando 20 linhas para garantir margem de segurança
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

# 2.5 PRÉ-PROCESSAMENTO DAS CARGAS (Com blindagem contra células vazias)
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

    cargas.append({"tipo": tipo, "forca": forca, "pos": pos, "param": param, "opcoes": opcoes})

# 3. MOTOR MATEMÁTICO ALGÉBRICO (Convenção: + Cima, - Baixo, + Direita, + Horário)
soma_fy, soma_fx, soma_mb_cargas = 0.0, 0.0, 0.0
str_fx, str_fy, str_mb = "", "", ""

for c in cargas:
    if c["tipo"] == "Pontual":
        soma_fy += c["forca"]
        momento = c["forca"] * (pos_b - c["pos"])
        soma_mb_cargas += momento
        dist_ate_b = abs(c["pos"] - pos_b)
        str_fy += f" {'+' if c['forca'] > 0 else '-'} {abs(c['forca']):.2f}"
        str_mb += f" {'+' if momento > 0 else '-'} {abs(c['forca']):.2f} \\cdot ({dist_ate_b:.2f})"
        
    elif c["tipo"] == "Distribuída":
        forca_resultante = c["forca"] * c["param"]
        cg_distribuida = c["pos"] + (c["param"] / 2.0)
        soma_fy += forca_resultante
        momento = forca_resultante * (pos_b - cg_distribuida)
        soma_mb_cargas += momento
        dist_ate_b = abs(cg_distribuida - pos_b)
        str_fy += f" {'+' if forca_resultante > 0 else '-'} ({abs(c['forca']):.2f} \\cdot {c['param']:.2f})"
        str_mb += f" {'+' if momento > 0 else '-'} ({abs(c['forca']):.2f} \\cdot {c['param']:.2f}) \\cdot ({dist_ate_b:.2f})"
        
    elif c["tipo"] == "Inclinada":
        rad = np.radians(c["param"])
        fy = c["forca"] * np.sin(rad)  # (+) para cima, (-) para baixo
        fx_mag = abs(c["forca"]) * np.cos(rad)
        fx = fx_mag if c["opcoes"] == "Direita" else -fx_mag  # (+) direita, (-) esquerda
        
        soma_fy += fy
        soma_fx += fx
        momento = fy * (pos_b - c["pos"])
        soma_mb_cargas += momento
        dist_ate_b = abs(c["pos"] - pos_b)
        
        str_fx += f" {'+' if fx > 0 else '-'} {abs(fx):.2f}"
        str_fy += f" {'+' if fy > 0 else '-'} {abs(fy):.2f}"
        str_mb += f" {'+' if momento > 0 else '-'} {abs(fy):.2f} \\cdot ({dist_ate_b:.2f})"
        
    elif c["tipo"] == "Momento":
        soma_mb_cargas += c["forca"]
        str_mb += f" {'+' if c['forca'] > 0 else '-'} {abs(c['forca']):.2f}"

dist_ab = pos_b - pos_a
ray = -soma_mb_cargas / dist_ab if dist_ab != 0 else 0.0
rb = -soma_fy - ray

if pino_em_a:
    ha = -soma_fx
    hb = 0.0
else:
    ha = 0.0
    hb = -soma_fx

# 3.5. DISCRETIZAÇÃO DE MACAULAY
X = np.linspace(0, float(vao), 1000)
N, V, M = np.zeros_like(X), np.zeros_like(X), np.zeros_like(X)

V += np.where(X >= pos_a, ray, 0)
M += np.where(X >= pos_a, ray * (X - pos_a), 0)
N += np.where(X >= pos_a, -ha, 0)

V += np.where(X >= pos_b, rb, 0)
M += np.where(X >= pos_b, rb * (X - pos_b), 0)
N += np.where(X >= pos_b, -hb, 0)

for c in cargas:
    if c["tipo"] == "Pontual":
        V += np.where(X >= c["pos"], c["forca"], 0)
        M += np.where(X >= c["pos"], c["forca"] * (X - c["pos"]), 0)
    elif c["tipo"] == "Distribuída":
        V += np.where(X >= c["pos"], c["forca"] * (X - c["pos"]), 0)
        M += np.where(X >= c["pos"], c["forca"] * ((X - c["pos"])**2) / 2, 0)
        fim_carga = c["pos"] + c["param"]
        V -= np.where(X >= fim_carga, c["forca"] * (X - fim_carga), 0)
        M -= np.where(X >= fim_carga, c["forca"] * ((X - fim_carga)**2) / 2, 0)
    elif c["tipo"] == "Inclinada":
        rad = np.radians(c["param"])
        fy = c["forca"] * np.sin(rad)
        fx_mag = abs(c["forca"]) * np.cos(rad)
        fx = fx_mag if c["opcoes"] == "Direita" else -fx_mag
        V += np.where(X >= c["pos"], fy, 0)
        M += np.where(X >= c["pos"], fy * (X - c["pos"]), 0)
        N += np.where(X >= c["pos"], -fx, 0)
    elif c["tipo"] == "Momento":
        M += np.where(X >= c["pos"], c["forca"], 0)

# Função auxiliar para desenhar o DCL (modo estudo ou modo resolvido)
def plotar_dcl(ax_dcl, mostrar_reacoes=False):
    ax_dcl.plot([0, vao], [0, 0], color='#2c3e50', linewidth=6, zorder=2)
    titulo_dcl = "Diagrama de Corpo Livre (DCL) — Resolvido" if mostrar_reacoes else "Diagrama de Corpo Livre (DCL) — Problema"
    ax_dcl.set_title(titulo_dcl, fontweight='bold')
    
    def draw_support(x, type_class, label):
        if type_class == 2:
            tri = plt.Polygon([[x, 0], [x - vao * 0.02, -1.0], [x + vao * 0.02, -1.0]], color='#7f8c8d', zorder=3)
            ax_dcl.add_patch(tri)
            ax_dcl.plot([x - vao * 0.03, x + vao * 0.03], [-1.0, -1.0], color='black', linewidth=2)
            for hx in np.linspace(x - vao * 0.025, x + vao * 0.02, 5):
                ax_dcl.plot([hx, hx - vao * 0.01], [-1.0, -1.2], color='black', linewidth=1)
            ax_dcl.text(x - vao * 0.035, -0.5, label, ha='right', va='center', fontweight='bold', color='#2c3e50')
            return -1.3
        elif type_class == 1:
            tri = plt.Polygon([[x, -0.2], [x - vao * 0.02, -1.2], [x + vao * 0.02, -1.2]], color='#7f8c8d', fill=False, linewidth=2, zorder=3)
            ax_dcl.add_patch(tri)
            circle = plt.Circle((x, -0.1), vao * 0.008, color='black', fill=False, linewidth=2, zorder=4)
            ax_dcl.add_patch(circle)
            ax_dcl.plot([x - vao * 0.03, x + vao * 0.03], [-1.2, -1.2], color='black', linewidth=2)
            ax_dcl.plot([x - vao * 0.03, x + vao * 0.03], [-1.4, -1.4], color='black', linewidth=2)
            ax_dcl.text(x + vao * 0.035, -0.6, label, ha='left', va='center', fontweight='bold', color='#2c3e50')
            return -1.5

    base_a = draw_support(pos_a, 2 if pino_em_a else 1, 'A')
    base_b = draw_support(pos_b, 1 if pino_em_a else 2, 'B')

    # Cargas aplicadas: (-) aponta para BAIXO, (+) aponta para CIMA
    for c in cargas:
        c_color = '#e74c3c'
        pos = c["pos"]
        forca = c["forca"]
        
        if c["tipo"] == "Pontual":
            # forca < 0 (baixo): cauda em y=+2, ponta em y=0
            # forca > 0 (cima): cauda em y=-2, ponta em y=0
            dy = 2.0 if forca < 0 else -2.0
            va_align = 'bottom' if forca < 0 else 'top'
            ax_dcl.annotate(
                f"{forca:+.2f} kN",
                xy=(pos, 0),
                xytext=(pos, dy),
                arrowprops=dict(facecolor=c_color, edgecolor=c_color, width=2, headwidth=7, shrink=0.0),
                ha='center',
                va=va_align,
                color=c_color,
                fontweight='bold'
            )
            
        elif c["tipo"] == "Distribuída":
            altura = 1.5 if forca < 0 else -1.5
            y_base = 0.0 if forca < 0 else -1.5
            rect = patches.Rectangle((pos, y_base), c["param"], 1.5, linewidth=1, edgecolor=c_color, facecolor=c_color, alpha=0.2)
            ax_dcl.add_patch(rect)
            n_setas = max(2, int(c["param"]) + 2)
            for xs in np.linspace(pos, pos + c["param"], n_setas):
                ax_dcl.annotate(
                    "",
                    xy=(xs, 0),
                    xytext=(xs, altura),
                    arrowprops=dict(facecolor=c_color, edgecolor=c_color, width=1, headwidth=5, shrink=0.0)
                )
            ax_dcl.text(
                pos + c["param"] / 2,
                altura + (0.35 if forca < 0 else -0.35),
                f"{forca:+.2f} kN/m",
                ha='center',
                va='center',
                color=c_color,
                fontweight='bold'
            )

        elif c["tipo"] == "Inclinada":
            rad = np.radians(c["param"])
            dy_mag = 2.0 * np.sin(rad)
            dx_mag = 2.0 * np.cos(rad)
            dy = dy_mag if forca < 0 else -dy_mag
            dx = -dx_mag if c["opcoes"] == "Direita" else dx_mag
            va_align = 'bottom' if forca < 0 else 'top'
            ha_align = 'right' if c["opcoes"] == "Direita" else 'left'
            ax_dcl.annotate(
                f"{forca:+.2f} kN ({c['param']:.0f}°)",
                xy=(pos, 0),
                xytext=(pos + dx, dy),
                arrowprops=dict(facecolor=c_color, edgecolor=c_color, width=2, headwidth=7, shrink=0.0),
                ha=ha_align,
                va=va_align,
                color=c_color,
                fontweight='bold'
            )
            
        elif c["tipo"] == "Momento":
            sentido = "↺" if c["opcoes"] == "Anti-horário" else "↻"
            ax_dcl.text(pos, 0.0, f"{sentido}", ha='center', va='center', color=c_color, fontweight='bold', fontsize=26)
            ax_dcl.text(pos, 0.85, f"{forca:+.2f} kNm", ha='center', va='bottom', color=c_color, fontweight='bold', fontsize=10)

    # Reações de Apoio (Ocultas como incógnitas ou Reveladas em verde)
    if not mostrar_reacoes:
        u_color = '#2980b9'
        # Incógnita R_A
        ax_dcl.annotate(
            "R_A = ?",
            xy=(pos_a, base_a),
            xytext=(pos_a, base_a - 2.3),
            arrowprops=dict(facecolor=u_color, edgecolor=u_color, width=1.5, headwidth=6, linestyle='--', shrink=0.0),
            ha='center',
            va='top',
            color=u_color,
            fontweight='bold'
        )
        # Incógnita R_B
        ax_dcl.annotate(
            "R_B = ?",
            xy=(pos_b, base_b),
            xytext=(pos_b, base_b - 2.3),
            arrowprops=dict(facecolor=u_color, edgecolor=u_color, width=1.5, headwidth=6, linestyle='--', shrink=0.0),
            ha='center',
            va='top',
            color=u_color,
            fontweight='bold'
        )
        # Incógnita Horizontal
        if pino_em_a:
            ax_dcl.annotate(
                "H_A = ?",
                xy=(pos_a - vao * 0.02, -0.6),
                xytext=(pos_a - vao * 0.12, -0.6),
                arrowprops=dict(facecolor=u_color, edgecolor=u_color, width=1.5, headwidth=6, linestyle='--', shrink=0.0),
                ha='right',
                va='center',
                color=u_color,
                fontweight='bold'
            )
        else:
            ax_dcl.annotate(
                "H_B = ?",
                xy=(pos_b + vao * 0.02, -0.6),
                xytext=(pos_b + vao * 0.12, -0.6),
                arrowprops=dict(facecolor=u_color, edgecolor=u_color, width=1.5, headwidth=6, linestyle='--', shrink=0.0),
                ha='left',
                va='center',
                color=u_color,
                fontweight='bold'
            )
    else:
        r_color = '#27ae60'
        # Reação Vertical A: (+) aponta para CIMA, (-) aponta para BAIXO
        if abs(ray) > 0.01:
            if ray > 0:
                ax_dcl.annotate(
                    f"R_A = {ray:+.2f} kN",
                    xy=(pos_a, base_a),
                    xytext=(pos_a, base_a - 2.5),
                    arrowprops=dict(facecolor=r_color, edgecolor=r_color, width=2, headwidth=7, shrink=0.0),
                    ha='center',
                    va='top',
                    color=r_color,
                    fontweight='bold'
                )
            else:
                ax_dcl.annotate(
                    f"R_A = {ray:+.2f} kN",
                    xy=(pos_a, base_a - 2.5),
                    xytext=(pos_a, base_a),
                    arrowprops=dict(facecolor=r_color, edgecolor=r_color, width=2, headwidth=7, shrink=0.0),
                    ha='center',
                    va='top',
                    color=r_color,
                    fontweight='bold'
                )

        # Reação Vertical B: (+) aponta para CIMA, (-) aponta para BAIXO
        if abs(rb) > 0.01:
            if rb > 0:
                ax_dcl.annotate(
                    f"R_B = {rb:+.2f} kN",
                    xy=(pos_b, base_b),
                    xytext=(pos_b, base_b - 2.5),
                    arrowprops=dict(facecolor=r_color, edgecolor=r_color, width=2, headwidth=7, shrink=0.0),
                    ha='center',
                    va='top',
                    color=r_color,
                    fontweight='bold'
                )
            else:
                ax_dcl.annotate(
                    f"R_B = {rb:+.2f} kN",
                    xy=(pos_b, base_b - 2.5),
                    xytext=(pos_b, base_b),
                    arrowprops=dict(facecolor=r_color, edgecolor=r_color, width=2, headwidth=7, shrink=0.0),
                    ha='center',
                    va='top',
                    color=r_color,
                    fontweight='bold'
                )

        # Reação Horizontal: (+) aponta para DIREITA, (-) aponta para ESQUERDA
        if pino_em_a and abs(ha) > 0.01:
            x_ponta = pos_a - vao * 0.02 if ha > 0 else pos_a - vao * 0.12
            x_cauda = pos_a - vao * 0.12 if ha > 0 else pos_a - vao * 0.02
            ax_dcl.annotate(
                f"H_A = {ha:+.2f} kN",
                xy=(x_ponta, -0.6),
                xytext=(x_cauda, -0.6),
                arrowprops=dict(facecolor=r_color, edgecolor=r_color, width=2, headwidth=7, shrink=0.0),
                ha='right',
                va='center',
                color=r_color,
                fontweight='bold'
            )
        elif not pino_em_a and abs(hb) > 0.01:
            x_ponta = pos_b + vao * 0.12 if hb > 0 else pos_b + vao * 0.02
            x_cauda = pos_b + vao * 0.02 if hb > 0 else pos_b + vao * 0.12
            ax_dcl.annotate(
                f"H_B = {hb:+.2f} kN",
                xy=(x_ponta, -0.6),
                xytext=(x_cauda, -0.6),
                arrowprops=dict(facecolor=r_color, edgecolor=r_color, width=2, headwidth=7, shrink=0.0),
                ha='left',
                va='center',
                color=r_color,
                fontweight='bold'
            )

    y_ruler = -5.0
    ax_dcl.annotate('', xy=(pos_a, y_ruler), xytext=(pos_b, y_ruler), arrowprops=dict(arrowstyle='<|-|>', color='#95a5a6', lw=1.5))
    ax_dcl.text((pos_a + pos_b) / 2, y_ruler - 0.2, f"{dist_ab:.2f} m", ha='center', va='top', color='#95a5a6', fontweight='bold')
    ax_dcl.plot([pos_a, pos_a], [-1.5, y_ruler], color='#95a5a6', linestyle=':', lw=1.5)
    ax_dcl.plot([pos_b, pos_b], [-1.5, y_ruler], color='#95a5a6', linestyle=':', lw=1.5)

    ax_dcl.set_xlim(-vao * 0.18, vao + vao * 0.18)
    ax_dcl.set_ylim(-7.0, 4.5)
    ax_dcl.axis('off')


# 4. EXIBIÇÃO (MODO ESTUDO vs MODO CONFERÊNCIA)
with col_plot:
    st.subheader("Análise Gráfica Estrutural")

    if not st.session_state.mostrar_resultados:
        # Exibe apenas o DCL do problema sem revelar as reações
        fig_prob, ax_prob = plt.subplots(figsize=(10, 4.5))
        plotar_dcl(ax_prob, mostrar_reacoes=False)
        st.pyplot(fig_prob)

        st.info("✏️ **Modo Estudo Ativo:** Tente calcular as reações de apoio ($R_A$, $R_B$ e $H$) e esboçar os diagramas no caderno. Quando quiser conferir ou se tiver dúvida no passo a passo, clique no botão abaixo.")
        st.button(
            "👁️ Mostrar Reações, Diagramas e Passo a Passo",
            on_click=alternar_resultados,
            type="primary",
            use_container_width=True
        )
    else:
        st.button(
            "🙈 Esconder Reações e Voltar ao Modo Estudo",
            on_click=alternar_resultados,
            use_container_width=True
        )

        # Cartões com o resumo das reações e sentido físico
        m1, m2, m3 = st.columns(3)
        m1.metric("Reação Vertical A (R_A)", f"{ray:+.2f} kN", "↑ Para cima" if ray >= 0 else "↓ Para baixo")
        m2.metric("Reação Vertical B (R_B)", f"{rb:+.2f} kN", "↑ Para cima" if rb >= 0 else "↓ Para baixo")
        if pino_em_a:
            m3.metric("Reação Horizontal A (H_A)", f"{ha:+.2f} kN", "→ Direita" if ha >= 0 else "← Esquerda")
        else:
            m3.metric("Reação Horizontal B (H_B)", f"{hb:+.2f} kN", "→ Direita" if hb >= 0 else "← Esquerda")

        fig, (ax_dcl, ax_n, ax_v, ax_m) = plt.subplots(
            4, 1,
            figsize=(10, 14),
            gridspec_kw={'height_ratios': [2, 1, 1, 1.5]},
            sharex=True
        )
        fig.subplots_adjust(hspace=0.3)

        # --- DCL RESOLVIDO ---
        plotar_dcl(ax_dcl, mostrar_reacoes=True)

        # --- ESFORÇO NORMAL (N) ---
        ax_n.plot(X, N, color='#e67e22', linewidth=2)
        ax_n.fill_between(X, 0, N, where=(N >= 0), color='#e67e22', alpha=0.3)
        ax_n.fill_between(X, 0, N, where=(N < 0), color='#d35400', alpha=0.3)
        ax_n.axhline(0, color='black', linewidth=1)
        ax_n.set_ylabel("Normal (N)\n[kN]", fontweight='bold')
        ax_n.grid(True, linestyle='--', alpha=0.6)

        # --- CORTANTE (V) ---
        ax_v.plot(X, V, color='#2980b9', linewidth=2)
        ax_v.fill_between(X, 0, V, where=(V >= 0), color='#3498db', alpha=0.3)
        ax_v.fill_between(X, 0, V, where=(V < 0), color='#e74c3c', alpha=0.3)
        ax_v.axhline(0, color='black', linewidth=1)
        ax_v.set_ylabel("Cortante (V)\n[kN]", fontweight='bold')
        ax_v.grid(True, linestyle='--', alpha=0.6)

        # --- MOMENTO FLETOR (M) ---
        ax_m.plot(X, M, color='#8e44ad', linewidth=2)
        ax_m.fill_between(X, 0, M, where=(M >= 0), color='#9b59b6', alpha=0.3)
        ax_m.fill_between(X, 0, M, where=(M < 0), color='#e74c3c', alpha=0.3)
        ax_m.axhline(0, color='black', linewidth=1)
        ax_m.set_ylabel("Momento (M)\n[kNm]", fontweight='bold')
        ax_m.invert_yaxis()
        ax_m.grid(True, linestyle='--', alpha=0.6)
        ax_m.set_xlabel("Posição da Viga X (m)", fontweight='bold')
        
        for ax in [ax_n, ax_v, ax_m]:
            ax.spines['top'].set_visible(False)
            ax.spines['right'].set_visible(False)

        st.pyplot(fig)

        # 5. MEMÓRIA DE CÁLCULO
        st.subheader("📝 Memória de Cálculo (Rastreabilidade)")
        
        with st.expander("Ver Equações e Explicação Passo a Passo", expanded=True):
            st.markdown("""
            **O Princípio do Equilíbrio Estático:** 
            Para que a estrutura permaneça estática, ela não pode transladar nem rotacionar. Adotamos **`+` para cima (↑)**, **`-` para baixo (↓)**, **`+` para a direita (→)** e **giro horário positivo (`+`)**:
            """)
            
            st.markdown("---")
            st.markdown("""
            👉 **Passo 1: Impedir a Rotação (A Escolha do Eixo B)**  
            Escolhemos o **Apoio B** como polo de referência. Forças que tendem a girar a viga no **sentido horário geram momentos positivos (+)**, e no sentido anti-horário geram momentos negativos (-).
            
            Como $R_A$ atua à esquerda de B, o sentido positivo (para cima) tende a girar a viga no sentido horário, entrando positiva na equação.
            """)
            st.latex(r"\textbf{1. Equilíbrio de Momentos em B } (\sum M_B = 0)")
            st.latex(f"R_A \\cdot ({dist_ab:.2f}) {str_mb} = 0")
            st.latex(f"R_A = \\frac{{{-soma_mb_cargas:.2f}}}{{{dist_ab:.2f}}} \\Rightarrow \\mathbf{{R_A = {ray:+.2f} \\, kN}}")
            
            st.markdown("---")
            st.markdown("""
            👉 **Passo 2: Impedir a Translação Vertical**  
            Somamos todas as forças verticais (**`+` para cima**, **`-` para baixo**) e igualamos a zero para obter $R_B$:
            """)
            st.latex(r"\textbf{2. Equilíbrio de Forças Verticais } (\sum F_y = 0)")
            st.latex(f"R_A + R_B {str_fy} = 0")
            st.latex(f"({ray:+.2f}) + R_B + ({soma_fy:+.2f}) = 0 \\Rightarrow \\mathbf{{R_B = {rb:+.2f} \\, kN}}")

            st.markdown("---")
            apoio_fixo_letra = "A" if pino_em_a else "B"
            st.markdown(f"""
            👉 **Passo 3: Impedir a Translação Horizontal**  
            Toda força horizontal (**`+` para a direita**, **`-` para a esquerda**) é absorvida pelo apoio de 2º Grau (pino fixo), configurado no **Apoio {apoio_fixo_letra}**.
            """)
            st.latex(r"\textbf{3. Equilíbrio de Forças Horizontais } (\sum F_x = 0)")
            
            if pino_em_a:
                st.latex(f"H_A {str_fx} = 0 \\Rightarrow \\mathbf{{H_A = {ha:+.2f} \\, kN}}")
            else:
                st.latex(f"H_B {str_fx} = 0 \\Rightarrow \\mathbf{{H_B = {hb:+.2f} \\, kN}}")
