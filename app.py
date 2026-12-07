import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as patches

# 1. Configuração da Página e Estilo Geral
st.set_page_config(
    page_title="Calculadora Estrutural — ResMat I",
    layout="wide",
    initial_sidebar_state="expanded"
)

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["DejaVu Sans", "Arial", "Helvetica"],
    "axes.edgecolor": "#CBD5E1",
    "axes.linewidth": 0.9,
})

st.title("Calculadora Estrutural — Resistência dos Materiais I")
st.caption("Análise Estática de Vigas Isostáticas e Diagramas de Esforços Internos | FCEE — UERJ")

# Controle de estado do Modo Estudo (oculta resultados por padrão)
if "mostrar_resultados" not in st.session_state:
    st.session_state.mostrar_resultados = False

def ocultar_resultados():
    st.session_state.mostrar_resultados = False

def alternar_resultados():
    st.session_state.mostrar_resultados = not st.session_state.mostrar_resultados

def fmt_num(val):
    """Formata números de forma limpa (ex: 6.00 -> 6, 3.45 -> 3.45, 0.0 -> 0)."""
    if abs(val) < 1e-9:
        return "0"
    return f"{val:.2f}".rstrip("0").rstrip(".")

# 2. Layout Principal
col_input, col_plot = st.columns([1.15, 2.05], gap="large")

with col_input:
    st.subheader("1. Geometria e Vínculos")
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
            "Posição X_A (m)",
            min_value=0.0,
            max_value=float(vao),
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
            "Posição X_B (m)",
            min_value=0.0,
            max_value=float(vao),
            value=float(vao),
            step=1.0,
            on_change=ocultar_resultados
        )
        vinculo_b = "Rolete (1º Grau)" if vinculo_a == "Pino (2º Grau)" else "Pino (2º Grau)"
        st.info(f"Vínculo em B: **{vinculo_b}**")

    pos_a = min(pos_a_in, pos_b_in)
    pos_b = max(pos_a_in, pos_b_in)
    if pos_a_in > pos_b_in:
        st.warning("As posições de A e B foram reordenadas para manter A à esquerda de B.")

    pino_em_a = (vinculo_a == "Pino (2º Grau)")

    st.subheader("2. Carregamentos Aplicados")
    st.markdown("Na tabela, use **`+` para cima** e **`-` para baixo**. No DCL, o sentido é representado pelas setas.")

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
                "Intensidade (+ ↑ / - ↓)",
                format="%.2f"
            ),
            "Posição X (m)": st.column_config.NumberColumn(
                "Pos. X (m)",
                min_value=0.0,
                max_value=float(vao)
            ),
            "Parâmetro (m ou °)": st.column_config.NumberColumn(
                "Comp. (m) / Âng. (°)",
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

# 2.5. PRÉ-PROCESSAMENTO DAS CARGAS
cargas = []
for _, row in df_cargas.iterrows():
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

    if abs(forca_raw) < 1e-9 and tipo != "Momento":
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

# 3. MOTOR MATEMÁTICO ALGÉBRICO (+ Cima, - Baixo, + Direita, + Horário)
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
        fy = c["forca"] * np.sin(rad)
        fx_mag = abs(c["forca"]) * np.cos(rad)
        fx = fx_mag if c["opcoes"] == "Direita" else -fx_mag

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

# 3.5. DISCRETIZAÇÃO DE MACAULAY (1.000 pontos)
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


# 4. MOTOR GRÁFICO ESTÉTICA CAD / ENGENHARIA
def draw_cad_arrow(ax, p_tail, p_head, color, lw=1.6, scale=13, ls="-", zorder=6):
    """Desenha seta vetorial fina e precisa estilo CAD/Ftool."""
    arrow = patches.FancyArrowPatch(
        p_tail,
        p_head,
        arrowstyle="-|>,head_length=6.5,head_width=3.6",
        mutation_scale=scale / 10.0,
        color=color,
        linewidth=lw,
        linestyle=ls,
        shrinkA=0,
        shrinkB=0,
        zorder=zorder
    )
    ax.add_patch(arrow)


def plotar_dcl(ax_dcl, mostrar_reacoes=False):
    # Escala geométrica proporcional ao vão para manter círculos e ângulos perfeitos em qualquer L
    s = vao / 22.0
    ax_dcl.set_aspect("equal")

    titulo = (
        "Diagrama de Corpo Livre (DCL) — Solução"
        if mostrar_reacoes
        else "Diagrama de Corpo Livre (DCL) — Modelo Estrutural"
    )
    ax_dcl.set_title(titulo, fontweight="bold", fontsize=12, pad=10, color="#0F172A", loc="left")

    # --- VIGA RETANGULAR TÉCNICA COM EIXO NEUTRO ---
    h_viga = 0.44 * s
    y_top = h_viga / 2.0
    y_bot = -h_viga / 2.0

    viga_body = patches.Rectangle(
        (0, y_bot),
        vao,
        h_viga,
        facecolor="#E2E8F0",
        edgecolor="#1E293B",
        linewidth=1.5,
        zorder=3
    )
    ax_dcl.add_patch(viga_body)

    # Linha de eixo neutro (traço-ponto técnico)
    ax_dcl.plot(
        [-0.015 * vao, vao + 0.015 * vao],
        [0, 0],
        color="#64748B",
        linestyle="-.",
        linewidth=0.8,
        alpha=0.8,
        zorder=4
    )

    # --- APOIOS (Simbologia clássica de aula com traço fino de engenharia) ---
    def draw_support(x, type_class, label, label_side="right"):
        w_tri = 0.48 * s
        if type_class == 2:
            # 2º Grau (Pino fixo articulado com hachura de engaste no solo)
            y_base_tri = y_bot - 0.85 * s
            tri = plt.Polygon(
                [[x, y_bot], [x - w_tri, y_base_tri], [x + w_tri, y_base_tri]],
                facecolor="#CBD5E1",
                edgecolor="#1E293B",
                linewidth=1.4,
                zorder=4
            )
            ax_dcl.add_patch(tri)
            # Pino de articulação no vértice
            pino = plt.Circle((x, y_bot), 0.07 * s, facecolor="white", edgecolor="#1E293B", linewidth=1.2, zorder=5)
            ax_dcl.add_patch(pino)
            # Linha de solo e hachuras a 45°
            w_solo = 0.72 * s
            ax_dcl.plot([x - w_solo, x + w_solo], [y_base_tri, y_base_tri], color="#0F172A", linewidth=1.6, zorder=5)
            for hx in np.linspace(x - w_solo + 0.12 * s, x + w_solo - 0.04 * s, 6):
                ax_dcl.plot(
                    [hx, hx - 0.16 * s],
                    [y_base_tri, y_base_tri - 0.18 * s],
                    color="#475569",
                    linewidth=1.0,
                    zorder=4
                )
            base_y = y_base_tri - 0.22 * s
        else:
            # 1º Grau (Rolete com círculo tangente e duas linhas paralelas)
            r_circ = 0.12 * s
            y_base_tri = y_bot - 0.92 * s
            circle = plt.Circle(
                (x, y_bot - r_circ),
                r_circ,
                facecolor="white",
                edgecolor="#1E293B",
                linewidth=1.4,
                zorder=5
            )
            ax_dcl.add_patch(circle)
            tri = plt.Polygon(
                [[x, y_bot - 2 * r_circ], [x - w_tri, y_base_tri], [x + w_tri, y_base_tri]],
                facecolor="white",
                edgecolor="#1E293B",
                linewidth=1.4,
                zorder=4
            )
            ax_dcl.add_patch(tri)
            w_solo = 0.72 * s
            gap = 0.15 * s
            ax_dcl.plot([x - w_solo, x + w_solo], [y_base_tri, y_base_tri], color="#0F172A", linewidth=1.6, zorder=5)
            ax_dcl.plot([x - w_solo, x + w_solo], [y_base_tri - gap, y_base_tri - gap], color="#0F172A", linewidth=1.6, zorder=5)
            base_y = y_base_tri - gap - 0.08 * s

        offset_lbl = 0.65 * s
        if label_side == "right":
            ax_dcl.text(x + offset_lbl, y_bot - 0.45 * s, label, ha="left", va="center", fontweight="bold", fontsize=10, color="#0F172A")
        else:
            ax_dcl.text(x - offset_lbl, y_bot - 0.45 * s, label, ha="right", va="center", fontweight="bold", fontsize=10, color="#0F172A")
        return base_y

    base_a = draw_support(pos_a, 2 if pino_em_a else 1, "A", label_side="right")
    base_b = draw_support(pos_b, 1 if pino_em_a else 2, "B", label_side="left")

    # --- CARGAS EXTERNAS (Sem sinais +/- no gráfico; apenas magnitude e seta vetorial) ---
    pontos_cota = {0.0, float(vao), pos_a, pos_b}
    c_load = "#B91C1C"  # Vermelho técnico sobrio

    for c in cargas:
        pos = c["pos"]
        forca = c["forca"]
        mag_txt = fmt_num(abs(forca))
        pontos_cota.add(pos)

        if c["tipo"] == "Pontual":
            comp = 1.65 * s
            if forca < 0:
                p_tail, p_head = (pos, y_top + comp), (pos, y_top)
                y_lbl, va_align = y_top + comp + 0.14 * s, "bottom"
            else:
                p_tail, p_head = (pos, y_bot - comp), (pos, y_bot)
                y_lbl, va_align = y_bot - comp - 0.14 * s, "top"

            draw_cad_arrow(ax_dcl, p_tail, p_head, color=c_load, lw=1.7, scale=13)
            ax_dcl.text(pos, y_lbl, f"{mag_txt} kN", ha="center", va=va_align, color=c_load, fontweight="semibold", fontsize=9.5)

        elif c["tipo"] == "Distribuída":
            pontos_cota.add(pos + c["param"])
            h_dist = 1.15 * s
            if forca < 0:
                y_rect, y_tail, y_head = y_top, y_top + h_dist, y_top
                y_lbl, va_align = y_top + h_dist + 0.16 * s, "bottom"
            else:
                y_rect, y_tail, y_head = y_bot - h_dist, y_bot - h_dist, y_bot
                y_lbl, va_align = y_bot - h_dist - 0.16 * s, "top"

            rect = patches.Rectangle(
                (pos, y_rect),
                c["param"],
                h_dist,
                linewidth=0.9,
                edgecolor=c_load,
                facecolor=c_load,
                alpha=0.10,
                zorder=2
            )
            ax_dcl.add_patch(rect)
            ax_dcl.plot([pos, pos + c["param"]], [y_tail, y_tail], color=c_load, linewidth=1.4, zorder=5)

            n_setas = max(2, min(10, int(round(c["param"] / max(0.8, s))) + 1))
            for xs in np.linspace(pos, pos + c["param"], n_setas):
                draw_cad_arrow(ax_dcl, (xs, y_tail), (xs, y_head), color=c_load, lw=1.1, scale=10)

            ax_dcl.text(
                pos + c["param"] / 2,
                y_lbl,
                f"{mag_txt} kN/m",
                ha="center",
                va=va_align,
                color=c_load,
                fontweight="semibold",
                fontsize=9.5
            )

        elif c["tipo"] == "Inclinada":
            rad = np.radians(c["param"])
            comp = 1.80 * s
            dy_mag = comp * np.sin(rad)
            dx_mag = comp * np.cos(rad)
            # Se direção = Direita, a seta aponta para a direita (cauda à esquerda)
            dx_tail = -dx_mag if c["opcoes"] == "Direita" else dx_mag
            ha_align = "right" if c["opcoes"] == "Direita" else "left"

            if forca < 0:
                p_tail, p_head = (pos + dx_tail, y_top + dy_mag), (pos, y_top)
                y_lbl, va_align = y_top + dy_mag + 0.12 * s, "bottom"
            else:
                p_tail, p_head = (pos + dx_tail, y_bot - dy_mag), (pos, y_bot)
                y_lbl, va_align = y_bot - dy_mag - 0.12 * s, "top"

            draw_cad_arrow(ax_dcl, p_tail, p_head, color=c_load, lw=1.7, scale=13)
            ax_dcl.text(
                pos + dx_tail,
                y_lbl,
                f"{mag_txt} kN ({fmt_num(c['param'])}°)",
                ha=ha_align,
                va=va_align,
                color=c_load,
                fontweight="semibold",
                fontsize=9.5
            )

        elif c["tipo"] == "Momento":
            r_arc = 0.62 * s
            if c["opcoes"] == "Anti-horário":
                p_ini, p_fim, rad_c = (pos, -r_arc), (pos, r_arc), 0.85
            else:
                p_ini, p_fim, rad_c = (pos, r_arc), (pos, -r_arc), -0.85

            arco = patches.FancyArrowPatch(
                p_ini,
                p_fim,
                connectionstyle=f"arc3,rad={rad_c}",
                arrowstyle="-|>,head_length=5.5,head_width=3.2",
                color=c_load,
                linewidth=1.6,
                zorder=7
            )
            ax_dcl.add_patch(arco)
            ax_dcl.scatter([pos], [0], color=c_load, s=14, zorder=8)
            ax_dcl.text(pos, r_arc + 0.22 * s, f"{mag_txt} kNm", ha="center", va="bottom", color=c_load, fontweight="semibold", fontsize=9.5)

    # --- REAÇÕES DE APOIO (Incógnitas ou Resolvidas sem sinal +/-) ---
    y_reac_ini = -2.85 * s
    y_reac_txt = -3.02 * s

    if not mostrar_reacoes:
        c_unk = "#1D4ED8"  # Azul cobalto técnico
        draw_cad_arrow(ax_dcl, (pos_a, y_reac_ini), (pos_a, base_a - 0.06 * s), color=c_unk, lw=1.4, scale=12, ls="--")
        ax_dcl.text(pos_a, y_reac_txt, "R_A = ?", ha="center", va="top", color=c_unk, fontweight="semibold", fontsize=9.5)

        draw_cad_arrow(ax_dcl, (pos_b, y_reac_ini), (pos_b, base_b - 0.06 * s), color=c_unk, lw=1.4, scale=12, ls="--")
        ax_dcl.text(pos_b, y_reac_txt, "R_B = ?", ha="center", va="top", color=c_unk, fontweight="semibold", fontsize=9.5)

        y_h = y_bot - 0.45 * s
        if pino_em_a:
            draw_cad_arrow(ax_dcl, (pos_a - 2.1 * s, y_h), (pos_a - 0.55 * s, y_h), color=c_unk, lw=1.4, scale=12, ls="--")
            ax_dcl.text(pos_a - 2.25 * s, y_h, "H_A = ?", ha="right", va="center", color=c_unk, fontweight="semibold", fontsize=9.5)
        else:
            draw_cad_arrow(ax_dcl, (pos_b + 2.1 * s, y_h), (pos_b + 0.55 * s, y_h), color=c_unk, lw=1.4, scale=12, ls="--")
            ax_dcl.text(pos_b + 2.25 * s, y_h, "H_B = ?", ha="left", va="center", color=c_unk, fontweight="semibold", fontsize=9.5)
    else:
        c_sol = "#047857"  # Verde esmeralda técnico
        # Reação Vertical A
        if abs(ray) > 1e-3:
            if ray > 0:
                draw_cad_arrow(ax_dcl, (pos_a, y_reac_ini), (pos_a, base_a - 0.06 * s), color=c_sol, lw=1.7, scale=13)
            else:
                draw_cad_arrow(ax_dcl, (pos_a, base_a - 0.06 * s), (pos_a, y_reac_ini), color=c_sol, lw=1.7, scale=13)
        ax_dcl.text(pos_a, y_reac_txt, f"R_A = {abs(ray):.2f} kN", ha="center", va="top", color=c_sol, fontweight="semibold", fontsize=9.5)

        # Reação Vertical B
        if abs(rb) > 1e-3:
            if rb > 0:
                draw_cad_arrow(ax_dcl, (pos_b, y_reac_ini), (pos_b, base_b - 0.06 * s), color=c_sol, lw=1.7, scale=13)
            else:
                draw_cad_arrow(ax_dcl, (pos_b, base_b - 0.06 * s), (pos_b, y_reac_ini), color=c_sol, lw=1.7, scale=13)
        ax_dcl.text(pos_b, y_reac_txt, f"R_B = {abs(rb):.2f} kN", ha="center", va="top", color=c_sol, fontweight="semibold", fontsize=9.5)

        # Reação Horizontal
        y_h = y_bot - 0.45 * s
        if pino_em_a:
            if abs(ha) > 1e-3:
                p_t = (pos_a - 2.1 * s, y_h) if ha > 0 else (pos_a - 0.55 * s, y_h)
                p_h = (pos_a - 0.55 * s, y_h) if ha > 0 else (pos_a - 2.1 * s, y_h)
                draw_cad_arrow(ax_dcl, p_t, p_h, color=c_sol, lw=1.7, scale=13)
            ax_dcl.text(pos_a - 2.25 * s, y_h, f"H_A = {abs(ha):.2f} kN", ha="right", va="center", color=c_sol, fontweight="semibold", fontsize=9.5)
        else:
            if abs(hb) > 1e-3:
                p_t = (pos_b + 0.55 * s, y_h) if hb > 0 else (pos_b + 2.1 * s, y_h)
                p_h = (pos_b + 2.1 * s, y_h) if hb > 0 else (pos_b + 0.55 * s, y_h)
                draw_cad_arrow(ax_dcl, p_t, p_h, color=c_sol, lw=1.7, scale=13)
            ax_dcl.text(pos_b + 2.25 * s, y_h, f"H_B = {abs(hb):.2f} kN", ha="left", va="center", color=c_sol, fontweight="semibold", fontsize=9.5)

    # --- RÉGUA DE COTAS CAD (Agrupamento inteligente sem sobreposição de texto) ---
    y_ruler = -4.55 * s
    c_dim = "#475569"

    # Linha principal do comprimento total da viga (0 até L)
    ax_dcl.annotate(
        "",
        xy=(0.0, y_ruler),
        xytext=(float(vao), y_ruler),
        arrowprops=dict(arrowstyle="<|-|>", color=c_dim, lw=1.1, mutation_scale=10)
    )
    ax_dcl.text(vao / 2.0, y_ruler - 0.22 * s, f"L = {fmt_num(vao)} m", ha="center", va="top", color="#1E293B", fontweight="bold", fontsize=9.5)

    # Linhas de chamada nas extremidades
    ax_dcl.plot([0.0, 0.0], [y_ruler - 0.18 * s, y_ruler + 0.35 * s], color="#94A3B8", linewidth=0.9)
    ax_dcl.plot([float(vao), float(vao)], [y_ruler - 0.18 * s, y_ruler + 0.35 * s], color="#94A3B8", linewidth=0.9)

    # Coordenadas internas (apoios intermediários e pontos de carga) sem colisão
    coords_internas = sorted(px for px in pontos_cota if 0.0 < px < float(vao))
    limiar_prox = max(0.7, vao * 0.065)

    grupos_x = []
    for px in coords_internas:
        if not grupos_x or (px - grupos_x[-1][-1]) > limiar_prox:
            grupos_x.append([px])
        else:
            grupos_x[-1].append(px)

    for idx_g, grupo in enumerate(grupos_x):
        for px in grupo:
            ax_dcl.plot([px, px], [y_ruler - 0.10 * s, y_ruler + 0.12 * s], color=c_dim, linewidth=1.1)

        x_centro = float(np.mean(grupo))
        if len(grupo) == 1:
            rotulo_x = f"x = {fmt_num(grupo[0])} m"
        elif len(grupo) <= 3:
            vals = "; ".join(fmt_num(v) for v in grupo)
            rotulo_x = f"x = {vals} m"
        else:
            rotulo_x = f"x = {fmt_num(grupo[0])}..{fmt_num(grupo[-1])} m"

        # Alterna altura quando dois grupos ficam próximos horizontalmente
        nivel_alto = False
        if idx_g > 0:
            x_ant = float(np.mean(grupos_x[idx_g - 1]))
            if (x_centro - x_ant) < vao * 0.16:
                nivel_alto = True

        y_rot = y_ruler + (0.52 * s if nivel_alto else 0.16 * s)
        ax_dcl.text(x_centro, y_rot, rotulo_x, ha="center", va="bottom", color="#334155", fontsize=8.3)

    ax_dcl.set_xlim(-0.20 * vao, 1.20 * vao)
    ax_dcl.set_ylim(-5.45 * s, 3.25 * s)
    ax_dcl.axis("off")


def anotar_picos(ax, x_arr, y_arr, unidade, cor, inverter=False):
    """Destaca valores máximo e mínimo nos diagramas de esforços internos."""
    if np.max(np.abs(y_arr)) < 1e-4:
        return
    idx_max = int(np.argmax(y_arr))
    idx_min = int(np.argmin(y_arr))

    for idx in {idx_max, idx_min}:
        val = y_arr[idx]
        if abs(val) < 1e-3:
            continue
        ax.scatter([x_arr[idx]], [val], color=cor, s=22, zorder=6)
        desloc_y = -11 if (val > 0 and not inverter) or (val < 0 and inverter) else 8
        ax.annotate(
            f"{val:.2f} {unidade}",
            xy=(x_arr[idx], val),
            xytext=(0, desloc_y),
            textcoords="offset points",
            ha="center",
            va="center",
            fontsize=8.5,
            fontweight="semibold",
            color="#0F172A",
            bbox=dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor="#CBD5E1", alpha=0.9)
        )


# 5. EXIBIÇÃO (MODO ESTUDO vs MODO CONFERÊNCIA)
with col_plot:
    st.subheader("Análise Gráfica Estrutural")

    if not st.session_state.mostrar_resultados:
        fig_prob, ax_prob = plt.subplots(figsize=(10.5, 4.2), dpi=180)
        plotar_dcl(ax_prob, mostrar_reacoes=False)
        fig_prob.tight_layout()
        st.pyplot(fig_prob)
        plt.close(fig_prob)

        st.info(
            "**Modo Estudo Ativo:** Resolva as reações de apoio ($R_A$, $R_B$ e $H$) e esboce os diagramas no caderno. "
            "Clique abaixo quando quiser conferir os resultados e o passo a passo."
        )
        st.button(
            "Mostrar Reações, Diagramas e Passo a Passo",
            on_click=alternar_resultados,
            type="primary",
            use_container_width=True
        )
    else:
        st.button(
            "Esconder Reações e Voltar ao Modo Estudo",
            on_click=alternar_resultados,
            use_container_width=True
        )

        m1, m2, m3 = st.columns(3)
        m1.metric("Reação Vertical A (R_A)", f"{abs(ray):.2f} kN", "↑ Para cima" if ray >= 0 else "↓ Para baixo")
        m2.metric("Reação Vertical B (R_B)", f"{abs(rb):.2f} kN", "↑ Para cima" if rb >= 0 else "↓ Para baixo")
        if pino_em_a:
            m3.metric("Reação Horizontal A (H_A)", f"{abs(ha):.2f} kN", "→ Direita" if ha >= 0 else "← Esquerda")
        else:
            m3.metric("Reação Horizontal B (H_B)", f"{abs(hb):.2f} kN", "→ Direita" if hb >= 0 else "← Esquerda")

        fig, (ax_dcl, ax_n, ax_v, ax_m) = plt.subplots(
            4, 1,
            figsize=(10.5, 13.5),
            dpi=180,
            gridspec_kw={"height_ratios": [2.1, 1.0, 1.0, 1.4]},
            sharex=True
        )
        fig.subplots_adjust(hspace=0.28)

        # --- DCL RESOLVIDO ---
        plotar_dcl(ax_dcl, mostrar_reacoes=True)

        # --- ESFORÇO NORMAL N(x) ---
        c_n = "#D97706"
        ax_n.plot(X, N, color=c_n, linewidth=1.8)
        ax_n.fill_between(X, 0, N, where=(N >= 0), color=c_n, alpha=0.18)
        ax_n.fill_between(X, 0, N, where=(N < 0), color="#B45309", alpha=0.18)
        ax_n.axhline(0, color="#334155", linewidth=1.0)
        ax_n.set_ylabel("Normal N\n[kN]", fontweight="bold", fontsize=9.5, color="#1E293B")
        anotar_picos(ax_n, X, N, "kN", c_n)

        # --- ESFORÇO CORTANTE V(x) ---
        c_v = "#1D4ED8"
        ax_v.plot(X, V, color=c_v, linewidth=1.8)
        ax_v.fill_between(X, 0, V, where=(V >= 0), color="#2563EB", alpha=0.16)
        ax_v.fill_between(X, 0, V, where=(V < 0), color="#DC2626", alpha=0.16)
        ax_v.axhline(0, color="#334155", linewidth=1.0)
        ax_v.set_ylabel("Cortante V\n[kN]", fontweight="bold", fontsize=9.5, color="#1E293B")
        anotar_picos(ax_v, X, V, "kN", c_v)

        # --- MOMENTO FLETOR M(x) ---
        c_m = "#6D28D9"
        ax_m.plot(X, M, color=c_m, linewidth=1.8)
        ax_m.fill_between(X, 0, M, where=(M >= 0), color="#7C3AED", alpha=0.16)
        ax_m.fill_between(X, 0, M, where=(M < 0), color="#DC2626", alpha=0.16)
        ax_m.axhline(0, color="#334155", linewidth=1.0)
        ax_m.set_ylabel("Momento M\n[kNm]", fontweight="bold", fontsize=9.5, color="#1E293B")
        ax_m.invert_yaxis()
        ax_m.set_xlabel("Posição ao longo da viga X (m)", fontweight="bold", fontsize=10, color="#1E293B")
        anotar_picos(ax_m, X, M, "kNm", c_m, inverter=True)

        for ax in [ax_n, ax_v, ax_m]:
            ax.grid(True, which="major", linestyle=":", linewidth=0.8, color="#CBD5E1", alpha=0.9)
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            ax.tick_params(labelsize=8.5, colors="#475569")

        st.pyplot(fig)
        plt.close(fig)

        # 6. MEMÓRIA DE CÁLCULO
        st.subheader("Memória de Cálculo Passo a Passo")

        with st.expander("Ver Equações de Equilíbrio Estático", expanded=True):
            st.markdown(
                "**Convenção adotada nas equações:** **`+` para cima (↑)**, **`-` para baixo (↓)**, "
                "**`+` para a direita (→)** e **giro horário positivo (`+`)**."
            )

            st.markdown("---")
            st.markdown(
                "**Passo 1 — Equilíbrio de Momentos em torno do Apoio B ($\\sum M_B = 0$):**  \n"
                "Escolhendo B como polo, eliminamos $R_B$ e $H_B$ da equação e isolamos $R_A$."
            )
            st.latex(r"\sum M_B = 0")
            st.latex(f"R_A \\cdot ({dist_ab:.2f}) {str_mb} = 0")
            st.latex(f"R_A = \\frac{{{-soma_mb_cargas:.2f}}}{{{dist_ab:.2f}}} \\Rightarrow \\mathbf{{R_A = {ray:+.2f} \\, kN}}")

            st.markdown("---")
            st.markdown(
                "**Passo 2 — Equilíbrio de Forças Verticais ($\\sum F_y = 0$):**  \n"
                "Somamos todas as cargas verticais e a reação $R_A$ já encontrada para obter $R_B$."
            )
            st.latex(r"\sum F_y = 0")
            st.latex(f"R_A + R_B {str_fy} = 0")
            st.latex(f"({ray:+.2f}) + R_B + ({soma_fy:+.2f}) = 0 \\Rightarrow \\mathbf{{R_B = {rb:+.2f} \\, kN}}")

            st.markdown("---")
            apoio_fixo_letra = "A" if pino_em_a else "B"
            st.markdown(
                f"**Passo 3 — Equilíbrio de Forças Horizontais ($\\sum F_x = 0$):**  \n"
                f"Toda ação horizontal é absorvida pelo apoio de 2º grau (pino fixo), posicionado em **{apoio_fixo_letra}**."
            )
            st.latex(r"\sum F_x = 0")

            if pino_em_a:
                st.latex(f"H_A {str_fx} = 0 \\Rightarrow \\mathbf{{H_A = {ha:+.2f} \\, kN}}")
            else:
                st.latex(f"H_B {str_fx} = 0 \\Rightarrow \\mathbf{{H_B = {hb:+.2f} \\, kN}}")
