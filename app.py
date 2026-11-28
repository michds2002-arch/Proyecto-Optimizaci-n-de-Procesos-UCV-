y copia esto otra vez import matplotlib.pyplot as plt
import streamlit as st

from prueba import (
    PALETA_GIRLY,
    calcular_azufre_salida,
    calcular_conversion,
    calcular_k,
    calcular_k0,
    calcular_q_horno,
    calcular_t_efluente,
    calcular_t_intercambiador,
    evaluar_punto,
    parametros_base,
    resolver_optimizacion_hds,
)


def aplicar_formato_ppm(valor):
    return f"{valor:.2e}" if 0 < abs(valor) < 0.001 else f"{valor:.4f}"


# ==============================================================================
# CONFIGURACIÓN VISUAL Y ESTILO GIRLY
# ==============================================================================

st.set_page_config(
    page_title="HDS Studio · Optimización Multiobjetivo",
    page_icon="💗",
    layout="wide",
)

# Estilo CSS suave en tonos rosa y lila
st.markdown(
    f"""
    <style>
        .stApp {{
            background: linear-gradient(180deg, {PALETA_GIRLY["fondo_suave"]} 0%, #FFFFFF 45%);
            color: {PALETA_GIRLY["texto"]};
        }}
        .block-container {{
            padding-top: 2rem;
        }}
        div[data-testid="stMetric"] {{
            background-color: #FFF0F6;
            border: 1px solid {PALETA_GIRLY["sens_baja"]};
            border-radius: 14px;
            padding: 12px 16px;
        }}
    </style>
    """,
    unsafe_allow_html=True,
)

# Encabezado principal
st.title("💗 Simulador & Optimización HDS: Conversión vs. Carga Térmica")
st.caption("Elaborado por **Michell Da Silva** y **Stephany González** · Ingeniería Química")
st.markdown(
    "Análisis multiobjetivo para maximizar la conversión de azufre ($X_S$) y minimizar la carga térmica del horno ($Q_{\\mathrm{horno}}$) bajo la restricción de calidad $S_{\\mathrm{out}} \\leq 10\\text{ ppm}$."
)

# ==============================================================================
# BARRA LATERAL: CONTROLES DEL PROCESO Y EVALUACIÓN PUNTUAL
# ==============================================================================

st.sidebar.header("🌸 Parámetros del Modelo")

flujo_masico = st.sidebar.number_input(
    "Flujo másico $\\dot{m}$ ($\\text{kg/h}$)",
    min_value=50000.0,
    max_value=200000.0,
    value=float(parametros_base["m_dot"]),
    step=2500.0,
)
azufre_alim = st.sidebar.number_input(
    "Azufre entrada $S_{\\text{in}}$ ($\\text{ppm}$)",
    min_value=100.0,
    max_value=1500.0,
    value=float(parametros_base["S_in"]),
    step=10.0,
)
calor_esp = st.sidebar.number_input(
    "Capacidad calorífica $C_p$ ($\\text{kJ/(kg}\\cdot\\text{K)}$)",
    min_value=1.0,
    max_value=5.0,
    value=float(parametros_base["Cp"]),
    step=0.05,
)
energia_act = st.sidebar.number_input(
    "Energía de activación $E_a$ ($\\text{J/mol}$)",
    min_value=40000.0,
    max_value=140000.0,
    value=float(parametros_base["Ea"]),
    step=1000.0,
)
tiempo_esp = st.sidebar.number_input(
    "Tiempo espacial $\\tau$ ($\\text{h}$)",
    min_value=0.1,
    max_value=2.0,
    value=float(parametros_base["tau"]),
    step=0.05,
)
temp_alim = st.sidebar.number_input(
    "Temperatura alimentación $T_{\\mathrm{alim}}$ ($\\text{K}$)",
    min_value=270.0,
    max_value=400.0,
    value=float(parametros_base["T_alim"]),
    step=5.0,
)

st.sidebar.divider()
st.sidebar.subheader("✨ Dominio de Decisión y Malla")

t_in_min = st.sidebar.number_input("$T_{\\mathrm{in}}$ mínima ($\\mathrm{K}$)", value=550.0, step=5.0)
t_in_max = st.sidebar.number_input("$T_{\\mathrm{in}}$ máxima ($\\mathrm{K}$)", value=650.0, step=5.0)
eps_min = st.sidebar.number_input("$\\epsilon$ mínima", value=0.60, min_value=0.0, max_value=1.0, step=0.05)
eps_max = st.sidebar.number_input("$\\epsilon$ máxima", value=0.90, min_value=0.0, max_value=1.0, step=0.05)
res_malla = st.sidebar.slider("Resolución de malla ($N \\times N$)", min_value=20, max_value=80, value=40, step=5)

st.sidebar.divider()
st.sidebar.subheader("🔍 Chequeo de Punto Operativo")
t_in_prueba = st.sidebar.slider("Probar $T_{\\mathrm{in}}$ ($\\mathrm{K}$)", min_value=550.0, max_value=650.0, value=600.0, step=1.0)
eps_prueba = st.sidebar.slider("Probar $\\epsilon$", min_value=0.50, max_value=1.00, value=0.80, step=0.01)

# Diccionario de parámetros activos
config_actual = {
    "m_dot": flujo_masico,
    "S_in": azufre_alim,
    "Cp": calor_esp,
    "Ea": energia_act,
    "R": 8.314,
    "tau": tiempo_esp,
    "T_alim": temp_alim,
}

# Resolver optimización y evaluar punto de prueba
resultado_opt = resolver_optimizacion_hds(t_in_min, t_in_max, eps_min, eps_max, res_malla, config_actual)
punto_prueba = evaluar_punto(t_in_prueba, eps_prueba, config_actual)

muestras = resultado_opt["resultados"]
factibles_list = resultado_opt["factibles"]
pareto_list = resultado_opt["pareto"]
knee_sol = resultado_opt["knee"]
f1_norm_arr = resultado_opt["f1_n"]
f2_norm_arr = resultado_opt["f2_n"]
ext_a1, ext_a2 = resultado_opt["a1"], resultado_opt["a2"]
ext_b1, ext_b2 = resultado_opt["b1"], resultado_opt["b2"]

# Indicador visible de calidad para el punto operativo seleccionado en la barra lateral
if punto_prueba["factible"]:
    st.success(
        f"💖 Punto de prueba ($T_{{\\mathrm{{in}}}}={t_in_prueba:.1f}\\text{{ K}}$, $\\epsilon={eps_prueba:.2f}$) **CUMPLE ESPECIFICACIÓN**: "
        f"$S_{{\\mathrm{{out}}}} = {punto_prueba['S_out']:.2f}\\text{{ ppm}} \\leq 10\\text{{ ppm}}$ | "
        f"$Q_{{\\mathrm{{horno}}}} = {punto_prueba['Q_kW']:.2f}\\text{{ kW}}$"
    )
else:
    st.error(
        f"💜 Punto de prueba ($T_{{\\mathrm{{in}}}}={t_in_prueba:.1f}\\text{{ K}}$, $\\epsilon={eps_prueba:.2f}$) **NO CUMPLE ESPECIFICACIÓN**: "
        f"$S_{{\\mathrm{{out}}}} = {punto_prueba['S_out']:.2f}\\text{{ ppm}} > 10\\text{{ ppm}}$ | "
        f"$Q_{{\\mathrm{{horno}}}} = {punto_prueba['Q_kW']:.2f}\\text{{ kW}}$"
    )

# ==============================================================================
# ESTRUCTURA POR PESTAÑAS
# ==============================================================================

tab_pareto, tab_knee, tab_sensibilidad = st.tabs(
    [
        "🌷 Frontera de Pareto y Puntos Clave",
        "💎 Knee Point Normalizado",
        "🎀 Sensibilidad (±10% y S_in)",
    ]
)

if len(pareto_list) >= 2 and knee_sol is not None:
    # --------------------------------------------------------------------------
    # PESTAÑA 1: FRONTERA DE PARETO
    # --------------------------------------------------------------------------
    with tab_pareto:
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Knee $T_{\\mathrm{in}}$ (K)", f"{knee_sol['T_in']:.2f}")
        k2.metric("Knee $S_{\\mathrm{out}}$ (ppm)", f"{knee_sol['S_out']:.2f}")
        k3.metric("Knee $Q_{\\mathrm{horno}}$ (kW)", f"{knee_sol['Q_kW']:.2f}")
        k4.metric("Factibilidad Malla", f"{len(factibles_list)}/{len(muestras)}")

        col_graf, col_info = st.columns([1.8, 1])

        with col_graf:
            f1_fact_vals = [item["f1"] for item in factibles_list]
            f2_fact_vals = [item["f2"] / 3600.0 for item in factibles_list]

            f1_par_vals = [pt["f1"] for pt in pareto_list]
            f2_par_vals = [pt["f2"] / 3600.0 for pt in pareto_list]

            fig_p, ax_p = plt.subplots(figsize=(8, 4.6))
            fig_p.patch.set_facecolor(PALETA_GIRLY["fondo_suave"])
            ax_p.set_facecolor("#FFFFFF")

            ax_p.scatter(
                f1_fact_vals,
                f2_fact_vals,
                color=PALETA_GIRLY["factible"],
                alpha=0.35,
                s=22,
                label="Factibles ($S_{\\mathrm{out}} \\leq 10\\text{ ppm}$)",
            )
            ax_p.plot(
                f1_par_vals,
                f2_par_vals,
                color=PALETA_GIRLY["pareto_linea"],
                marker="o",
                markersize=5,
                linewidth=2.3,
                label="Frontera de Pareto",
            )
            ax_p.scatter(
                [knee_sol["f1"]],
                [knee_sol["Q_kW"]],
                color=PALETA_GIRLY["knee_point"],
                s=130,
                zorder=6,
                edgecolors="#FFFFFF",
                linewidth=1.5,
                label="Knee point",
            )

            ax_p.set_xlabel("$f_1 = 1 - X_S$ (minimizar no-conversión)", color=PALETA_GIRLY["texto"])
            ax_p.set_ylabel("$f_2 = Q_{\\mathrm{horno}}$ ($\\mathrm{kW}$)", color=PALETA_GIRLY["texto"])
            ax_p.set_title("Frontera de Pareto en el Espacio Factible", color=PALETA_GIRLY["texto"], fontweight="bold")
            ax_p.tick_params(colors=PALETA_GIRLY["texto"])
            ax_p.grid(True, linestyle="--", alpha=0.35, color=PALETA_GIRLY["no_factible"])
            ax_p.legend(frameon=True, facecolor="#FFF5F9", edgecolor=PALETA_GIRLY["sens_baja"])

            try:
                fig_p.tight_layout()
            except ValueError:
                pass

            st.pyplot(fig_p)

        with col_info:
            st.markdown("### 💌 Puntos Representativos")
            puntos_destacados = [
                {"Perfil": "Máx. conversión factible", "datos": pareto_list[0]},
                {"Perfil": "Knee point (equilibrio)", "datos": knee_sol},
                {"Perfil": "Mín. carga horno factible", "datos": pareto_list[-1]},
            ]
            resumen_puntos = [
                {
                    "Perfil": item["Perfil"],
                    "T_in (K)": round(item["datos"]["T_in"], 2),
                    "eps": round(item["datos"]["epsilon"], 3),
                    "S_out (ppm)": aplicar_formato_ppm(item["datos"]["S_out"]),
                    "Q (kW)": round(item["datos"]["Q_kW"], 2),
                }
                for item in puntos_destacados
            ]
            st.table(resumen_puntos)

    # --------------------------------------------------------------------------
    # PESTAÑA 2: KNEE POINT NORMALIZADO
    # --------------------------------------------------------------------------
    with tab_knee:
        st.markdown("### 💎 Distancia Perpendicular en Objetivos Normalizados (Min-Max)")
        st.write(
            "Ambos objetivos se expresan como minimización ($1 - X_S$ y $Q_{\\mathrm{horno}}$), se escalan entre 0 y 1 y se selecciona el punto más alejado perpendicularmente de la recta entre extremos."
        )

        fig_n, ax_n = plt.subplots(figsize=(8.2, 4.2))
        fig_n.patch.set_facecolor(PALETA_GIRLY["fondo_suave"])
        ax_n.set_facecolor("#FFFFFF")

        ax_n.plot(
            f1_norm_arr,
            f2_norm_arr,
            color=PALETA_GIRLY["pareto_puntos"],
            marker="o",
            linewidth=2.2,
            label="Frontera normalizada",
        )
        ax_n.plot(
            [ext_a1, ext_b1],
            [ext_a2, ext_b2],
            color=PALETA_GIRLY["cuerda_extremos"],
            linestyle="--",
            linewidth=1.8,
            label="Recta entre extremos",
        )
        ax_n.scatter(
            [knee_sol["f1_norm"]],
            [knee_sol["f2_norm"]],
            color=PALETA_GIRLY["knee_point"],
            s=135,
            zorder=6,
            edgecolors="#FFFFFF",
            linewidth=1.5,
            label="Knee point (distancia máxima)",
        )

        ax_n.set_xlabel("$\\tilde{f}_1$ (no-conversión normalizada)", color=PALETA_GIRLY["texto"])
        ax_n.set_ylabel("$\\tilde{f}_2$ (carga térmica normalizada)", color=PALETA_GIRLY["texto"])
        ax_n.set_title("Selección Geométrica del Knee Point", color=PALETA_GIRLY["texto"], fontweight="bold")
        ax_n.tick_params(colors=PALETA_GIRLY["texto"])
        ax_n.grid(True, linestyle="--", alpha=0.35, color=PALETA_GIRLY["no_factible"])
        ax_n.legend(frameon=True, facecolor="#FFF5F9", edgecolor=PALETA_GIRLY["sens_baja"])

        try:
            fig_n.tight_layout()
        except ValueError:
            pass

        st.pyplot(fig_n)

    # --------------------------------------------------------------------------
    # PESTAÑA 3: SENSIBILIDAD (±10% Y S_IN)
    # --------------------------------------------------------------------------
    with tab_sensibilidad:
        st.markdown("### 🎀 Perturbaciones de ±10% Evaluadas en el Knee Point")

        t_base_knee = knee_sol["T_in"]
        eps_base_knee = knee_sol["epsilon"]
        k0_ref = calcular_k0(config_actual["Ea"], config_actual["tau"], config_actual["R"])

        registros_sens = []
        for param_nombre in ["m_dot", "Cp", "Ea", "k0", "tau"]:
            for factor_pert, etiqueta_pert in [(0.90, "-10%"), (1.10, "+10%")]:
                p_pert = config_actual.copy()
                k0_pert = k0_ref * factor_pert if param_nombre == "k0" else k0_ref
                if param_nombre != "k0":
                    p_pert[param_nombre] = p_pert[param_nombre] * factor_pert

                k_val = calcular_k(t_base_knee, k0_pert, p_pert["Ea"], p_pert["R"])
                x_val = calcular_conversion(k_val, p_pert["tau"])
                s_val = calcular_azufre_salida(p_pert["S_in"], x_val)
                t_efl_val = calcular_t_efluente(t_base_knee, x_val)
                t_int_val = calcular_t_intercambiador(t_efl_val, eps_base_knee, p_pert["T_alim"])
                q_kjh_val, q_kw_val = calcular_q_horno(p_pert["m_dot"], p_pert["Cp"], t_base_knee, t_int_val)

                registros_sens.append(
                    {
                        "Parámetro": param_nombre,
                        "Perturbación": etiqueta_pert,
                        "S_out (ppm)": round(s_val, 3),
                        "Factible (<=10 ppm)": bool(s_val <= 10.0),
                        "Q_horno (kJ/h)": round(q_kjh_val, 1),
                        "Q_horno (kW)": round(q_kw_val, 2),
                    }
                )

        st.dataframe(registros_sens, use_container_width=True)

        # Gráfico comparativo de Q_horno (kW) ante perturbaciones -10% vs +10%
        etiquetas_ejes = [f"{r['Parámetro']} ({r['Perturbación']})" for r in registros_sens]
        valores_kw = [r["Q_horno (kW)"] for r in registros_sens]
        colores_barras = [
            PALETA_GIRLY["sens_baja"] if "(-10%)" in lbl else PALETA_GIRLY["sens_alta"]
            for lbl in etiquetas_ejes
        ]

        fig_s, ax_s = plt.subplots(figsize=(8.5, 3.8))
        fig_s.patch.set_facecolor(PALETA_GIRLY["fondo_suave"])
        ax_s.set_facecolor("#FFFFFF")
        ax_s.barh(etiquetas_ejes, valores_kw, color=colores_barras, edgecolor=PALETA_GIRLY["knee_point"], linewidth=0.6)
        ax_s.set_xlabel("Carga térmica del horno $Q_{\\mathrm{horno}}$ ($\\mathrm{kW}$)", color=PALETA_GIRLY["texto"])
        ax_s.set_title("Impacto Energético de Perturbaciones ±10%", color=PALETA_GIRLY["texto"], fontweight="bold")
        ax_s.tick_params(colors=PALETA_GIRLY["texto"])
        ax_s.grid(True, axis="x", linestyle="--", alpha=0.35, color=PALETA_GIRLY["no_factible"])

        try:
            fig_s.tight_layout()
        except ValueError:
            pass

        st.pyplot(fig_s)

        st.markdown("### 🌸 Exploración de $S_{\\mathrm{in}}$ en el Rango [450, 550] ppm")
        tabla_sin = []
        for s_in_niv in [450.0, 500.0, 550.0]:
            p_sin = config_actual.copy()
            p_sin["S_in"] = s_in_niv
            k0_s = calcular_k0(p_sin["Ea"], p_sin["tau"], p_sin["R"])
            k_s = calcular_k(t_base_knee, k0_s, p_sin["Ea"], p_sin["R"])
            x_s = calcular_conversion(k_s, p_sin["tau"])
            s_out_s = calcular_azufre_salida(p_sin["S_in"], x_s)
            tabla_sin.append(
                {
                    "S_in (ppm)": s_in_niv,
                    "S_out en Knee (ppm)": round(s_out_s, 3),
                    "Factible (<=10 ppm)": bool(s_out_s <= 10.0),
                }
            )

        st.table(tabla_sin)

else:
    st.warning("💜 No hay suficientes puntos factibles para formar una frontera de Pareto con los parámetros actuales.")
