import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as patches

# 1. Configuração da Página e Estilo Técnico
st.set_page_config(
    page_title="Calculadora Estrutural — ResMat I",
    layout="wide",
    initial_sidebar_state="expanded"
)

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["DejaVu Sans", "Arial", "Helvetica"],
    "axes.edgecolor": "#334155",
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

def limpar_zero(val):
    return 0.0 if abs(val) < 1e-9 else val

def fmt_num(val):
    """Formata números sem zeros desnecessários (ex: 6.00 -> 6, 3.45 -> 3.45)."""
    val = limpar_zero(val)
    if val == 0.0:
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
        pos_a_raw = st.number_input(
            "Posição xA (m)",
            min_value=0.0,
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
        pos_b_raw = st.number_input(
            "Posição xB (m)",
            min_value=0.0,
            value=float(vao),
            step=1.0,
            on_change=ocultar_resultados
        )
        vinculo_b = "Rolete (1º Grau)" if vinculo_a == "Pino (2º Grau)" else "Pino (2º Grau)"
        st.info(f"Vínculo em B: **{vinculo_b}**")

    pos_a_clamped = float(np.clip(pos_a_raw, 0.0, float(vao)))
    pos_b_clamped = float(np.clip(pos_b_raw, 0.0, float(vao)))

    if abs(pos_a_clamped - pos_b_clamped) < 1e-6:
        st.error("Os apoios A e B não podem ocupar a mesma posição X. Ajuste uma das posições.")
        st.stop()

    pos_a = min(pos_a_clamped, pos_b_clamped)
    pos_b = max(pos_a_clamped, pos_b_clamped)
    if pos_a_clamped > pos_b_clamped:
        st.warning("As posições de A e B foram reordenadas para manter A à esquerda de B.")

    pino_em_a = (vinculo_a == "Pino (2º Grau)")

    st.subheader("2. Carregamentos Aplicados (até 20 ações)")
    st.markdown("Na tabela, use **`+` para cima** e **`-` para baixo**. No DCL, apenas as setas indicam o sentido.")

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
                min_value=0.0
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

    if abs(forca_raw) < 1e-9:
        continue

    pos_val = row.get("Posição X (m)")
    pos = float(np.clip(float(pos_val), 0.0, float(vao))) if pd.notna(pos_val) else 0.0

    param_val = row.get("Parâmetro (m ou °)")
    param = float(param_val) if pd.notna(param_val) else 0.0

    opcoes = row.get("Opções (Dir/Sentido)")
    if pd.isna(opcoes):
        opcoes = "N/A"

    if tipo == "Distribuída":
        param = max(0.0, min(float(vao) - pos, param))
        if param <= 1e-9:
            continue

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
ray = limpar_zero(-soma_mb_cargas / dist_ab if dist_ab != 0 else 0.0)
rb = limpar_zero(-soma_fy - ray)

if pino_em_a:
    fx_a = limpar_zero(-soma_fx)
    fx_b = 0.0
else:
    fx_a = 0.0
    fx_b = limpar_zero(-soma_fx)

# 3.5. DISCRETIZAÇÃO DE MACAULAY (1.000 pontos)
X = np.linspace(0, float(vao), 1000)
N, V, M = np.zeros_like(X), np.zeros_like(X), np.zeros_like(X)

V += np.where(X >= pos_a, ray, 0)
M += np.where(X >= pos_a, ray * (X - pos_a), 0)
N += np.where(X >= pos_a, -fx_a, 0)

V += np.where(X >= pos_b, rb, 0)
M += np.where(X >= pos_b, rb * (X - pos_b), 0)
N += np.where(X >= pos_b, -fx_b, 0)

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


# 4. MOTOR GRÁFICO: DCL MONOCROMÁTICO TÉCNICO + DIAGRAMAS COLORIDOS
class LabelPlacer:
    """Distribui rótulos em camadas verticais para evitar colisões mesmo com 20 forças."""
    def __init__(self, vao, y_base, direction=1, tier_step=0.45):
        self.vao = vao
        self.y_base = y_base
        self.direction = direction  # +1 acima da viga, -1 abaixo da viga
        self.tier_step = tier_step
        self.lanes = []

    def place(self, x, text, min_clearance_y=None):
        w = max(0.052 * self.vao, len(text) * 0.0132 * self.vao)
        x0, x1 = x - w / 2.0, x + w / 2.0
        pad = 0.014 * self.vao

        tier = 0
        while True:
            if tier >= len(self.lanes):
                self.lanes.append([])

            y_cand = self.y_base + self.direction * (tier * self.tier_step)
            if min_clearance_y is not None:
                if self.direction > 0 and y_cand < min_clearance_y:
                    tier += 1
                    continue
                if self.direction < 0 and y_cand > min_clearance_y:
                    tier += 1
                    continue

            conflict = any(not (x1 + pad < ox0 or x0 - pad > ox1) for (ox0, ox1) in self.lanes[tier])
            if not conflict:
                self.lanes[tier].append((x0, x1))
                return y_cand, tier
            tier += 1


def draw_tech_arrow(ax, p_tail, p_head, color="#000000", lw=1.35, scale=11.5, ls="-", zorder=6):
    arrow = patches.FancyArrowPatch(
        p_tail,
        p_head,
        arrowstyle="-|>,head_length=5.8,head_width=3.0",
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
    s = vao / 24.0
    ax_dcl.set_aspect("equal")

    titulo = (
        "Diagrama de Corpo Livre (DCL) — Solução"
        if mostrar_reacoes
        else "Diagrama de Corpo Livre (DCL) — Modelo Estrutural"
    )
    ax_dcl.set_title(titulo, fontweight="bold", fontsize=11.5, pad=10, color="#000000", loc="left")

    # --- VIGA TÉCNICA MONOCROMÁTICA ---
    h_viga = 0.28 * s
    y_top = h_viga / 2.0
    y_bot = -h_viga / 2.0

    viga_body = patches.Rectangle(
        (0, y_bot),
        vao,
        h_viga,
        facecolor="#FFFFFF",
        edgecolor="#000000",
        linewidth=1.55,
        zorder=3
    )
    ax_dcl.add_patch(viga_body)

    ax_dcl.plot(
        [-0.012 * vao, vao + 0.012 * vao],
        [0, 0],
        color="#555555",
        linestyle="-.",
        linewidth=0.75,
        zorder=4
    )

    # --- APOIOS ---
    def draw_support(x, type_class, label, label_side="right"):
        w_tri = 0.40 * s
        if type_class == 2:
            y_base_tri = y_bot - 0.72 * s
            tri = plt.Polygon(
                [[x, y_bot], [x - w_tri, y_base_tri], [x + w_tri, y_base_tri]],
                facecolor="#FFFFFF",
                edgecolor="#000000",
                linewidth=1.35,
                zorder=4
            )
            ax_dcl.add_patch(tri)
            pino = plt.Circle((x, y_bot), 0.06 * s, facecolor="#FFFFFF", edgecolor="#000000", linewidth=1.2, zorder=5)
            ax_dcl.add_patch(pino)

            w_solo = 0.60 * s
            ax_dcl.plot([x - w_solo, x + w_solo], [y_base_tri, y_base_tri], color="#000000", linewidth=1.5, zorder=5)
            for hx in np.linspace(x - w_solo + 0.10 * s, x + w_solo - 0.04 * s, 5):
                ax_dcl.plot(
                    [hx, hx - 0.14 * s],
                    [y_base_tri, y_base_tri - 0.16 * s],
                    color="#000000",
                    linewidth=0.9,
                    zorder=4
                )
            base_y = y_base_tri - 0.20 * s
        else:
            r_circ = 0.10 * s
            y_base_tri = y_bot - 0.78 * s
            circle = plt.Circle(
                (x, y_bot - r_circ),
                r_circ,
                facecolor="#FFFFFF",
                edgecolor="#000000",
                linewidth=1.35,
                zorder=5
            )
            ax_dcl.add_patch(circle)
            tri = plt.Polygon(
                [[x, y_bot - 2 * r_circ], [x - w_tri, y_base_tri], [x + w_tri, y_base_tri]],
                facecolor="#FFFFFF",
                edgecolor="#000000",
                linewidth=1.35,
                zorder=4
            )
            ax_dcl.add_patch(tri)

            w_solo = 0.60 * s
            gap = 0.13 * s
            ax_dcl.plot([x - w_solo, x + w_solo], [y_base_tri, y_base_tri], color="#000000", linewidth=1.5, zorder=5)
            ax_dcl.plot([x - w_solo, x + w_solo], [y_base_tri - gap, y_base_tri - gap], color="#000000", linewidth=1.5, zorder=5)
            base_y = y_base_tri - gap - 0.06 * s

        offset_lbl = 0.52 * s
        if label_side == "right":
            ax_dcl.text(x + offset_lbl, y_bot - 0.38 * s, label, ha="left", va="center", fontweight="bold", fontsize=9.5, color="#000000")
        else:
            ax_dcl.text(x - offset_lbl, y_bot - 0.38 * s, label, ha="right", va="center", fontweight="bold", fontsize=9.5, color="#000000")
        return base_y

    base_a = draw_support(pos_a, 2 if pino_em_a else 1, "A", label_side="right")
    base_b = draw_support(pos_b, 1 if pino_em_a else 2, "B", label_side="left")

    # --- CARGAS APLICADAS COM GERENCIAMENTO ANTI-SOBREPOSIÇÃO ---
    pontos_cota = {0.0, float(vao), pos_a, pos_b}
    c_ink = "#000000"

    top_placer = LabelPlacer(vao, y_base=y_top + 1.50 * s, direction=1, tier_step=0.44 * s)
    bot_placer = LabelPlacer(vao, y_base=y_bot - 1.50 * s, direction=-1, tier_step=0.44 * s)

    dist_top_layers = []
    dist_bot_layers = []

    cargas_ord = sorted(cargas, key=lambda item: (item["pos"], item["tipo"]))

    max_y_top = y_top + 1.8 * s
    min_y_bot = min(base_a, base_b) - 1.7 * s

    for c in cargas_ord:
        pos = c["pos"]
        forca = c["forca"]
        mag_txt = fmt_num(abs(forca))
        pontos_cota.add(pos)

        if c["tipo"] == "Pontual":
            comp = 1.32 * s
            lbl = f"{mag_txt} kN"
            if forca < 0:
                p_tail, p_head = (pos, y_top + comp), (pos, y_top)
                y_lbl, tier = top_placer.place(pos, lbl)
                va_align = "bottom"
                if tier > 0:
                    ax_dcl.plot([pos, pos], [y_top + comp, y_lbl - 0.04 * s], color="#666666", linestyle=":", linewidth=0.75, zorder=4)
                max_y_top = max(max_y_top, y_lbl + 0.35 * s)
            else:
                p_tail, p_head = (pos, y_bot - comp), (pos, y_bot)
                y_lbl, tier = bot_placer.place(pos, lbl)
                va_align = "top"
                if tier > 0:
                    ax_dcl.plot([pos, pos], [y_bot - comp, y_lbl + 0.04 * s], color="#666666", linestyle=":", linewidth=0.75, zorder=4)
                min_y_bot = min(min_y_bot, y_lbl - 0.35 * s)

            draw_tech_arrow(ax_dcl, p_tail, p_head, color=c_ink, lw=1.35, scale=11.5)
            ax_dcl.text(pos, y_lbl, lbl, ha="center", va=va_align, color=c_ink, fontsize=8.8)

        elif c["tipo"] == "Distribuída":
            x_fim = pos + c["param"]
            comp_dist = c["param"]
            pontos_cota.add(x_fim)
            lbl = f"{mag_txt} kN/m"
            x_mid = pos + comp_dist / 2.0

            if forca < 0:
                layer_idx = 0
                while True:
                    if layer_idx >= len(dist_top_layers):
                        dist_top_layers.append([])
                    if not any(not (x_fim <= ox0 or pos >= ox1) for (ox0, ox1) in dist_top_layers[layer_idx]):
                        dist_top_layers[layer_idx].append((pos, x_fim))
                        break
                    layer_idx += 1

                h_dist = (0.90 + layer_idx * 0.42) * s
                y_base_r, y_tail, y_head = y_top, y_top + h_dist, y_top
                y_lbl, tier = top_placer.place(x_mid, lbl, min_clearance_y=y_tail + 0.12 * s)
                va_align = "bottom"
                if y_lbl > y_tail + 0.18 * s:
                    ax_dcl.plot([x_mid, x_mid], [y_tail, y_lbl - 0.04 * s], color="#666666", linestyle=":", linewidth=0.75, zorder=4)
                max_y_top = max(max_y_top, y_lbl + 0.35 * s)
            else:
                layer_idx = 0
                while True:
                    if layer_idx >= len(dist_bot_layers):
                        dist_bot_layers.append([])
                    if not any(not (x_fim <= ox0 or pos >= ox1) for (ox0, ox1) in dist_bot_layers[layer_idx]):
                        dist_bot_layers[layer_idx].append((pos, x_fim))
                        break
                    layer_idx += 1

                h_dist = (0.90 + layer_idx * 0.42) * s
                y_base_r, y_tail, y_head = y_bot - h_dist, y_bot - h_dist, y_bot
                y_lbl, tier = bot_placer.place(x_mid, lbl, min_clearance_y=y_tail - 0.12 * s)
                va_align = "top"
                if y_lbl < y_tail - 0.18 * s:
                    ax_dcl.plot([x_mid, x_mid], [y_tail, y_lbl + 0.04 * s], color="#666666", linestyle=":", linewidth=0.75, zorder=4)
                min_y_bot = min(min_y_bot, y_lbl - 0.35 * s)

            rect = patches.Rectangle(
                (pos, y_base_r),
                comp_dist,
                h_dist,
                linewidth=0.85,
                edgecolor="#000000",
                facecolor="#F3F4F6",
                alpha=0.65,
                zorder=2
            )
            ax_dcl.add_patch(rect)
            ax_dcl.plot([pos, x_fim], [y_tail, y_tail], color="#000000", linewidth=1.15, zorder=5)

            n_setas = max(2, min(6, int(round(comp_dist / max(1.2, s * 1.4))) + 1))
            for xs in np.linspace(pos, x_fim, n_setas):
                draw_tech_arrow(ax_dcl, (xs, y_tail), (xs, y_head), color="#000000", lw=0.85, scale=8.5)

            ax_dcl.text(x_mid, y_lbl, lbl, ha="center", va=va_align, color="#000000", fontsize=8.8)

        elif c["tipo"] == "Inclinada":
            rad = np.radians(c["param"])
            comp = 1.42 * s
            dy_mag = comp * np.sin(rad)
            dx_mag = comp * np.cos(rad)
            dx_tail = -dx_mag if c["opcoes"] == "Direita" else dx_mag
            lbl = f"{mag_txt} kN ({fmt_num(c['param'])}°)"
            x_tail = pos + dx_tail

            if forca < 0:
                p_tail, p_head = (x_tail, y_top + dy_mag), (pos, y_top)
                y_lbl, tier = top_placer.place(x_tail, lbl, min_clearance_y=y_top + dy_mag + 0.08 * s)
                va_align = "bottom"
                if y_lbl > y_top + dy_mag + 0.14 * s:
                    ax_dcl.plot([x_tail, x_tail], [y_top + dy_mag, y_lbl - 0.04 * s], color="#666666", linestyle=":", linewidth=0.75, zorder=4)
                max_y_top = max(max_y_top, y_lbl + 0.35 * s)
            else:
                p_tail, p_head = (x_tail, y_bot - dy_mag), (pos, y_bot)
                y_lbl, tier = bot_placer.place(x_tail, lbl, min_clearance_y=y_bot - dy_mag - 0.08 * s)
                va_align = "top"
                if y_lbl < y_bot - dy_mag - 0.14 * s:
                    ax_dcl.plot([x_tail, x_tail], [y_bot - dy_mag, y_lbl + 0.04 * s], color="#666666", linestyle=":", linewidth=0.75, zorder=4)
                min_y_bot = min(min_y_bot, y_lbl - 0.35 * s)

            draw_tech_arrow(ax_dcl, p_tail, p_head, color=c_ink, lw=1.35, scale=11.5)
            ax_dcl.text(x_tail, y_lbl, lbl, ha="center", va=va_align, color=c_ink, fontsize=8.8)

        elif c["tipo"] == "Momento":
            # Arco semicircular de 210° posicionado logo acima da viga
            r_arc = 0.42 * s
            y_arc_center = y_top + 0.60 * s
            lbl = f"{mag_txt} kNm"

            # Ponto na face superior da viga + linha de chamada até o centro do giro
            ax_dcl.scatter([pos], [y_top], color="#000000", s=11, zorder=8)
            ax_dcl.plot([pos, pos], [y_top, y_arc_center], color="#555555", linestyle=":", linewidth=0.85, zorder=5)

            if forca < 0:
                # Anti-horário (CCW): varre da direita (-15°) por cima (90°) até a esquerda (195°)
                theta_ini, theta_fim = -15.0, 195.0
                thetas = np.radians(np.linspace(theta_ini, theta_fim - 18.0, 50))
                rad_end = np.radians(theta_fim)
                tx, ty = -np.sin(rad_end), np.cos(rad_end)
            else:
                # Horário (CW): varre da esquerda (195°) por cima (90°) até a direita (-15°)
                theta_ini, theta_fim = 195.0, -15.0
                thetas = np.radians(np.linspace(theta_ini, theta_fim + 18.0, 50))
                rad_end = np.radians(theta_fim)
                tx, ty = np.sin(rad_end), -np.cos(rad_end)

            x_arc = pos + r_arc * np.cos(thetas)
            y_arc = y_arc_center + r_arc * np.sin(thetas)
            ax_dcl.plot(x_arc, y_arc, color="#000000", linewidth=1.35, solid_capstyle="round", zorder=7)

            # Ponta de seta triangular proporcional em coordenadas reais
            x_tip = pos + r_arc * np.cos(rad_end)
            y_tip = y_arc_center + r_arc * np.sin(rad_end)
            l_head = 0.22 * s
            w_head = 0.11 * s
            nx, ny = -ty, tx
            xb, yb = x_tip - l_head * tx, y_tip - l_head * ty

            tri_seta = plt.Polygon(
                [
                    [x_tip, y_tip],
                    [xb + w_head * nx, yb + w_head * ny],
                    [xb - w_head * nx, yb - w_head * ny],
                ],
                facecolor="#000000",
                edgecolor="#000000",
                linewidth=0.6,
                zorder=8
            )
            ax_dcl.add_patch(tri_seta)

            y_topo_arco = y_arc_center + r_arc
            y_lbl, tier = top_placer.place(pos, lbl, min_clearance_y=y_topo_arco + 0.14 * s)
            if y_lbl > y_topo_arco + 0.22 * s:
                ax_dcl.plot([pos, pos], [y_topo_arco + 0.04 * s, y_lbl - 0.04 * s], color="#666666", linestyle=":", linewidth=0.75, zorder=4)
            ax_dcl.text(pos, y_lbl, lbl, ha="center", va="bottom", color="#000000", fontsize=8.8)
            max_y_top = max(max_y_top, y_lbl + 0.35 * s)

    # --- REAÇÕES DE APOIO (Ra, Rb, FxA / FxB) ---
    y_reac_ini = min(base_a, base_b) - 1.15 * s
    y_reac_txt = y_reac_ini - 0.14 * s
    min_y_bot = min(min_y_bot, y_reac_txt - 0.42 * s)

    if not mostrar_reacoes:
        draw_tech_arrow(ax_dcl, (pos_a, y_reac_ini), (pos_a, base_a - 0.05 * s), color="#000000", lw=1.15, scale=10.5, ls="--")
        ax_dcl.text(pos_a, y_reac_txt, r"$R_a$ = ?", ha="center", va="top", color="#000000", fontsize=9.0)

        draw_tech_arrow(ax_dcl, (pos_b, y_reac_ini), (pos_b, base_b - 0.05 * s), color="#000000", lw=1.15, scale=10.5, ls="--")
        ax_dcl.text(pos_b, y_reac_txt, r"$R_b$ = ?", ha="center", va="top", color="#000000", fontsize=9.0)

        y_h = y_bot - 0.38 * s
        if pino_em_a:
            draw_tech_arrow(ax_dcl, (pos_a - 1.75 * s, y_h), (pos_a - 0.48 * s, y_h), color="#000000", lw=1.15, scale=10.5, ls="--")
            ax_dcl.text(pos_a - 1.88 * s, y_h, r"$F_{xA}$ = ?", ha="right", va="center", color="#000000", fontsize=9.0)
        else:
            draw_tech_arrow(ax_dcl, (pos_b + 1.75 * s, y_h), (pos_b + 0.48 * s, y_h), color="#000000", lw=1.15, scale=10.5, ls="--")
            ax_dcl.text(pos_b + 1.88 * s, y_h, r"$F_{xB}$ = ?", ha="left", va="center", color="#000000", fontsize=9.0)
    else:
        if abs(ray) > 1e-3:
            if ray > 0:
                draw_tech_arrow(ax_dcl, (pos_a, y_reac_ini), (pos_a, base_a - 0.05 * s), color="#000000", lw=1.45, scale=11.5)
            else:
                draw_tech_arrow(ax_dcl, (pos_a, base_a - 0.05 * s), (pos_a, y_reac_ini), color="#000000", lw=1.45, scale=11.5)
        ax_dcl.text(pos_a, y_reac_txt, rf"$R_a$ = {abs(ray):.2f} kN", ha="center", va="top", color="#000000", fontweight="bold", fontsize=9.0)

        if abs(rb) > 1e-3:
            if rb > 0:
                draw_tech_arrow(ax_dcl, (pos_b, y_reac_ini), (pos_b, base_b - 0.05 * s), color="#000000", lw=1.45, scale=11.5)
            else:
                draw_tech_arrow(ax_dcl, (pos_b, base_b - 0.05 * s), (pos_b, y_reac_ini), color="#000000", lw=1.45, scale=11.5)
        ax_dcl.text(pos_b, y_reac_txt, rf"$R_b$ = {abs(rb):.2f} kN", ha="center", va="top", color="#000000", fontweight="bold", fontsize=9.0)

        y_h = y_bot - 0.38 * s
        if pino_em_a:
            if abs(fx_a) > 1e-3:
                p_t = (pos_a - 1.75 * s, y_h) if fx_a > 0 else (pos_a - 0.48 * s, y_h)
                p_h = (pos_a - 0.48 * s, y_h) if fx_a > 0 else (pos_a - 1.75 * s, y_h)
                draw_tech_arrow(ax_dcl, p_t, p_h, color="#000000", lw=1.45, scale=11.5)
            ax_dcl.text(pos_a - 1.88 * s, y_h, rf"$F_{{xA}}$ = {abs(fx_a):.2f} kN", ha="right", va="center", color="#000000", fontweight="bold", fontsize=9.0)
        else:
            if abs(fx_b) > 1e-3:
                p_t = (pos_b + 0.48 * s, y_h) if fx_b > 0 else (pos_b + 1.75 * s, y_h)
                p_h = (pos_b + 1.75 * s, y_h) if fx_b > 0 else (pos_b + 0.48 * s, y_h)
                draw_tech_arrow(ax_dcl, p_t, p_h, color="#000000", lw=1.45, scale=11.5)
            ax_dcl.text(pos_b + 1.88 * s, y_h, rf"$F_{{xB}}$ = {abs(fx_b):.2f} kN", ha="left", va="center", color="#000000", fontweight="bold", fontsize=9.0)

    # --- RÉGUA DE COTAS TÉCNICA ---
    y_ruler = min_y_bot - 0.55 * s
    c_dim = "#222222"

    ax_dcl.annotate(
        "",
        xy=(0.0, y_ruler),
        xytext=(float(vao), y_ruler),
        arrowprops=dict(arrowstyle="<|-|>", color=c_dim, lw=0.95, mutation_scale=9)
    )
    ax_dcl.text(vao / 2.0, y_ruler - 0.18 * s, f"L = {fmt_num(vao)} m", ha="center", va="top", color="#000000", fontweight="bold", fontsize=9.0)

    ax_dcl.plot([0.0, 0.0], [y_ruler - 0.14 * s, y_ruler + 0.25 * s], color="#555555", linewidth=0.8)
    ax_dcl.plot([float(vao), float(vao)], [y_ruler - 0.14 * s, y_ruler + 0.25 * s], color="#555555", linewidth=0.8)

    coords_internas = sorted(px for px in pontos_cota if 0.0 < px < float(vao))
    ruler_placer = LabelPlacer(vao, y_base=y_ruler + 0.12 * s, direction=1, tier_step=0.34 * s)

    for px in coords_internas:
        ax_dcl.plot([px, px], [y_ruler - 0.08 * s, y_ruler + 0.09 * s], color=c_dim, linewidth=0.9)
        rot = f"x={fmt_num(px)}"
        y_cand, tier = ruler_placer.place(px, rot)
        if tier <= 1:
            ax_dcl.text(px, y_cand, rot, ha="center", va="bottom", color="#333333", fontsize=7.8)

    ax_dcl.set_xlim(-0.20 * vao, 1.20 * vao)
    ax_dcl.set_ylim(y_ruler - 0.65 * s, max_y_top + 0.25 * s)
    ax_dcl.axis("off")

    span_x = 1.40 * vao
    span_y = (max_y_top + 0.25 * s) - (y_ruler - 0.65 * s)
    return span_y / span_x


def anotar_picos(ax, x_arr, y_arr, unidade, cor, inverter=False):
    """Destaca valores máximo e mínimo nos diagramas de esforços internos."""
    if np.max(np.abs(y_arr)) < 1e-4:
        return
    idx_max = int(np.argmax(y_arr))
    idx_min = int(np.argmin(y_arr))

    for idx in {idx_max, idx_min}:
        val = limpar_zero(y_arr[idx])
        if abs(val) < 1e-3:
            continue
        ax.scatter([x_arr[idx]], [val], color=cor, s=20, zorder=6)
        desloc_y = -11 if (val > 0 and not inverter) or (val < 0 and inverter) else 8
        ax.annotate(
            f"{val:.2f} {unidade}",
            xy=(x_arr[idx], val),
            xytext=(0, desloc_y),
            textcoords="offset points",
            ha="center",
            va="center",
            fontsize=8.3,
            fontweight="semibold",
            color="#0F172A",
            bbox=dict(boxstyle="round,pad=0.16", facecolor="white", edgecolor="#CBD5E1", linewidth=0.7, alpha=0.92)
        )


# 5. EXIBIÇÃO (MODO ESTUDO vs MODO CONFERÊNCIA)
with col_plot:
    st.subheader("Análise Gráfica Estrutural")

    if not st.session_state.mostrar_resultados:
        fig_prob, ax_prob = plt.subplots(figsize=(10.5, 4.4), dpi=180)
        ratio_dcl = plotar_dcl(ax_prob, mostrar_reacoes=False)
        fig_prob.set_size_inches(10.5, max(3.6, min(7.5, 10.5 * ratio_dcl + 0.5)))
        fig_prob.tight_layout()
        st.pyplot(fig_prob)
        plt.close(fig_prob)

        st.info(
            "**Modo Estudo Ativo:** Resolva as reações de apoio ($R_a$, $R_b$ e $F_x$) e esboce os diagramas no caderno. "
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
        m1.metric("Reação Vertical A (Ra)", f"{abs(ray):.2f} kN", "↑ Para cima" if ray >= 0 else "↓ Para baixo")
        m2.metric("Reação Vertical B (Rb)", f"{abs(rb):.2f} kN", "↑ Para cima" if rb >= 0 else "↓ Para baixo")
        if pino_em_a:
            m3.metric("Reação Horizontal A (FxA)", f"{abs(fx_a):.2f} kN", "→ Direita" if fx_a >= 0 else "← Esquerda")
        else:
            m3.metric("Reação Horizontal B (FxB)", f"{abs(fx_b):.2f} kN", "→ Direita" if fx_b >= 0 else "← Esquerda")

        fig_tmp, ax_tmp = plt.subplots()
        ratio_dcl = plotar_dcl(ax_tmp, mostrar_reacoes=True)
        plt.close(fig_tmp)
        h_ratio_dcl = max(1.8, min(3.8, ratio_dcl * 5.2))

        fig, (ax_dcl, ax_n, ax_v, ax_m) = plt.subplots(
            4, 1,
            figsize=(10.5, 11.5 + h_ratio_dcl),
            dpi=180,
            gridspec_kw={"height_ratios": [h_ratio_dcl, 1.0, 1.0, 1.35]},
            sharex=True
        )
        fig.subplots_adjust(hspace=0.26)

        # --- DCL RESOLVIDO (Monocromático técnico) ---
        plotar_dcl(ax_dcl, mostrar_reacoes=True)

        # --- ESFORÇO NORMAL N(x) (Colorido) ---
        c_n = "#E67E22"
        ax_n.plot(X, N, color=c_n, linewidth=1.8)
        ax_n.fill_between(X, 0, N, where=(N >= 0), color="#E67E22", alpha=0.25)
        ax_n.fill_between(X, 0, N, where=(N < 0), color="#D35400", alpha=0.28)
        ax_n.axhline(0, color="#1E293B", linewidth=1.0)
        ax_n.set_ylabel("Normal (N)\n[kN]", fontweight="bold", fontsize=9.2, color="#1E293B")
        anotar_picos(ax_n, X, N, "kN", c_n)

        # --- ESFORÇO CORTANTE V(x) (Colorido) ---
        c_v = "#2980B9"
        ax_v.plot(X, V, color=c_v, linewidth=1.8)
        ax_v.fill_between(X, 0, V, where=(V >= 0), color="#3498DB", alpha=0.25)
        ax_v.fill_between(X, 0, V, where=(V < 0), color="#E74C3C", alpha=0.25)
        ax_v.axhline(0, color="#1E293B", linewidth=1.0)
        ax_v.set_ylabel("Cortante (V)\n[kN]", fontweight="bold", fontsize=9.2, color="#1E293B")
        anotar_picos(ax_v, X, V, "kN", c_v)

        # --- MOMENTO FLETOR M(x) (Colorido) ---
        c_m = "#8E44AD"
        ax_m.plot(X, M, color=c_m, linewidth=1.8)
        ax_m.fill_between(X, 0, M, where=(M >= 0), color="#9B59B6", alpha=0.25)
        ax_m.fill_between(X, 0, M, where=(M < 0), color="#E74C3C", alpha=0.25)
        ax_m.axhline(0, color="#1E293B", linewidth=1.0)
        ax_m.set_ylabel("Momento (M)\n[kNm]", fontweight="bold", fontsize=9.2, color="#1E293B")
        ax_m.invert_yaxis()
        ax_m.set_xlabel("Posição da Viga X (m)", fontweight="bold", fontsize=9.5, color="#1E293B")
        anotar_picos(ax_m, X, M, "kNm", c_m, inverter=True)

        for ax in [ax_n, ax_v, ax_m]:
            ax.grid(True, which="major", linestyle="--", linewidth=0.7, color="#CBD5E1", alpha=0.8)
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            ax.tick_params(labelsize=8.4, colors="#334155")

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
                "Escolhendo B como polo, eliminamos $R_b$ e $F_{xB}$ da equação e isolamos $R_a$."
            )
            st.latex(r"\sum M_B = 0")
            st.latex(f"R_a \\cdot ({dist_ab:.2f}) {str_mb} = 0")
            st.latex(f"R_a = \\frac{{{-soma_mb_cargas:.2f}}}{{{dist_ab:.2f}}} \\Rightarrow \\mathbf{{R_a = {ray:+.2f} \\, kN}}")

            st.markdown("---")
            st.markdown(
                "**Passo 2 — Equilíbrio de Forças Verticais ($\\sum F_y = 0$):**  \n"
                "Somamos todas as cargas verticais e a reação $R_a$ já encontrada para obter $R_b$."
            )
            st.latex(r"\sum F_y = 0")
            st.latex(f"R_a + R_b {str_fy} = 0")
            st.latex(f"({ray:+.2f}) + R_b + ({soma_fy:+.2f}) = 0 \\Rightarrow \\mathbf{{R_b = {rb:+.2f} \\, kN}}")

            st.markdown("---")
            apoio_fixo_letra = "A" if pino_em_a else "B"
            st.markdown(
                f"**Passo 3 — Equilíbrio de Forças Horizontais ($\\sum F_x = 0$):**  \n"
                f"Toda ação horizontal é absorvida pelo apoio de 2º grau (pino fixo), posicionado em **{apoio_fixo_letra}**."
            )
            st.latex(r"\sum F_x = 0")

            if pino_em_a:
                st.latex(f"F_{{xA}} {str_fx} = 0 \\Rightarrow \\mathbf{{F_{{xA}} = {fx_a:+.2f} \\, kN}}")
            else:
                st.latex(f"F_{{xB}} {str_fx} = 0 \\Rightarrow \\mathbf{{F_{{xB}} = {fx_b:+.2f} \\, kN}}")
