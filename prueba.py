import numpy as np


# ==============================================================================
# 1. FUNCIONES DEL MODELO CINÉTICO Y TÉRMICO (HDS)
# ==============================================================================

# Calibra k0 para cumplir X_ref a T_ref
def calcular_k0(Ea, tau, R=8.314, T_ref=600.0, X_ref=0.985):
    numerador_ln = -np.log(1 - X_ref)
    denominador_arr = tau * np.exp(-Ea / (R * T_ref))
    factor_preexp = numerador_ln / denominador_arr
    return factor_preexp


# Calcula la constante de velocidad k(T_in) con Arrhenius
def calcular_k(T_in, k0, Ea, R=8.314):
    const_cinetica = k0 * np.exp(-Ea / (R * T_in))
    return const_cinetica


# Calcula conversión de azufre X_S en reactor de primer orden
def calcular_conversion(k, tau):
    conversion_s = 1 - np.exp(-k * tau)
    return conversion_s


# Calcula concentración final de azufre S_out (ppm)
def calcular_azufre_salida(S_in, X_S):
    azufre_final = S_in * (1 - X_S)
    return azufre_final


# Calcula temperatura del efluente con elevación adiabática pedagógica
def calcular_t_efluente(T_in, X_S, delta_T_max=15.0):
    salto_termico = delta_T_max * X_S
    temp_salida_reactor = T_in + salto_termico
    return temp_salida_reactor


# Calcula temperatura tras el intercambiador alimentación-efluente
def calcular_t_intercambiador(T_efluente, epsilon, T_alim=300.0):
    temp_precalentada = T_alim + epsilon * (T_efluente - T_alim)
    return temp_precalentada


# Calcula la carga térmica del horno en kJ/h y kW (sin recortar negativos)
def calcular_q_horno(m_dot, Cp, T_in, T_intercambiador):
    carga_kjh = m_dot * Cp * (T_in - T_intercambiador)
    carga_kw = carga_kjh / 3600.0
    return carga_kjh, carga_kw


# ==============================================================================
# 2. EVALUACIÓN PUNTUAL Y GRID SEARCH / PARETO / KNEE POINT
# ==============================================================================

parametros_base = {
    "m_dot": 100000.0,
    "S_in": 500.0,
    "Cp": 2.5,
    "Ea": 80000.0,
    "R": 8.314,
    "tau": 0.5,
    "T_alim": 300.0,
}


# Evalúa un par (T_in, epsilon) y devuelve diccionario con métricas y factibilidad
def evaluar_punto(T_in, epsilon, params=parametros_base):
    k0 = calcular_k0(params["Ea"], params["tau"], params["R"])
    k = calcular_k(T_in, k0, params["Ea"], params["R"])
    X_S = calcular_conversion(k, params["tau"])
    S_out = calcular_azufre_salida(params["S_in"], X_S)
    factible = bool(S_out <= 10.0)

    T_efluente = calcular_t_efluente(T_in, X_S)
    T_intercambiador = calcular_t_intercambiador(T_efluente, epsilon, params["T_alim"])
    Q_kJh, Q_kW = calcular_q_horno(params["m_dot"], params["Cp"], T_in, T_intercambiador)

    return {
        "T_in": T_in,
        "epsilon": epsilon,
        "X_S": X_S,
        "S_out": S_out,
        "factible": factible,
        "T_efluente": T_efluente,
        "T_intercambiador": T_intercambiador,
        "Q_kJh": Q_kJh,
        "Q_kW": Q_kW,
    }


# Ejecuta búsqueda en malla, filtra factibles, extrae Pareto y calcula knee point
def resolver_optimizacion_hds(T_min, T_max, eps_min, eps_max, n_grid, params=parametros_base):
    malla_T = np.linspace(T_min, T_max, n_grid)
    malla_eps = np.linspace(eps_min, eps_max, n_grid)

    muestras_malla = []
    for temp_entrada in malla_T:
        for efect_interc in malla_eps:
            k0 = calcular_k0(params["Ea"], params["tau"], params["R"])
            k = calcular_k(temp_entrada, k0, params["Ea"], params["R"])
            X_S = calcular_conversion(k, params["tau"])
            S_out = calcular_azufre_salida(params["S_in"], X_S)
            factible = bool(S_out <= 10.0)

            T_efl = calcular_t_efluente(temp_entrada, X_S)
            T_int = calcular_t_intercambiador(T_efl, efect_interc, params["T_alim"])
            Q_kJh, Q_kW = calcular_q_horno(params["m_dot"], params["Cp"], temp_entrada, T_int)

            muestras_malla.append({
                "T_in": temp_entrada,
                "epsilon": efect_interc,
                "X_S": X_S,
                "S_out": S_out,
                "factible": factible,
                "Q_kJh": Q_kJh,
                "Q_kW": Q_kW,
                "f1": 1.0 - X_S,
                "f2": Q_kJh,
            })

    # Solo candidatos que cumplen S_out <= 10 ppm
    candidatos_factibles = [item for item in muestras_malla if item["factible"]]

    # Filtrado de puntos no dominados (minimizar f1 y f2)
    frente_pareto = []
    for cand_a in candidatos_factibles:
        es_dominado = any(
            (cand_b["f1"] <= cand_a["f1"] and cand_b["f2"] <= cand_a["f2"])
            and (cand_b["f1"] < cand_a["f1"] or cand_b["f2"] < cand_a["f2"])
            for cand_b in candidatos_factibles
        )
        if not es_dominado:
            frente_pareto.append(cand_a)

    frente_pareto.sort(key=lambda pt: pt["f1"])

    punto_rodilla = None
    f1_n = np.array([])
    f2_n = np.array([])
    a1 = a2 = b1 = b2 = 0.0

    # Normalización min-max y distancia perpendicular máxima a la cuerda extrema
    if len(frente_pareto) >= 2:
        arr_f1 = np.array([pt["f1"] for pt in frente_pareto])
        arr_f2 = np.array([pt["f2"] for pt in frente_pareto])

        amp_f1 = np.max(arr_f1) - np.min(arr_f1)
        amp_f2 = np.max(arr_f2) - np.min(arr_f2)

        f1_n = (arr_f1 - np.min(arr_f1)) / amp_f1 if amp_f1 != 0 else np.zeros_like(arr_f1)
        f2_n = (arr_f2 - np.min(arr_f2)) / amp_f2 if amp_f2 != 0 else np.zeros_like(arr_f2)

        a1, a2 = f1_n[0], f2_n[0]
        b1, b2 = f1_n[-1], f2_n[-1]
        norma_cuerda = np.sqrt((b1 - a1) ** 2 + (b2 - a2) ** 2)

        for idx, pt in enumerate(frente_pareto):
            dist_num = abs((b1 - a1) * (a2 - f2_n[idx]) - (a1 - f1_n[idx]) * (b2 - a2))
            pt["dist_knee"] = (dist_num / norma_cuerda) if norma_cuerda != 0 else 0.0
            pt["f1_norm"] = float(f1_n[idx])
            pt["f2_norm"] = float(f2_n[idx])

        punto_rodilla = max(frente_pareto, key=lambda pt: pt["dist_knee"])

    return {
        "resultados": muestras_malla,
        "factibles": candidatos_factibles,
        "pareto": frente_pareto,
        "knee": punto_rodilla,
        "f1_n": f1_n,
        "f2_n": f2_n,
        "a1": a1,
        "a2": a2,
        "b1": b1,
        "b2": b2,
    }


# ==============================================================================
# 3. PALETA DE COLORES GIRLY (PARA MATPLOTLIB / STREAMLIT)
# ==============================================================================

PALETA_GIRLY = {
    "fondo_suave": "#FFF5F9",      # Rosa nube muy claro
    "factible": "#FF85B3",         # Rosa chicle pastel
    "no_factible": "#E6D6F5",      # Lila lavanda suave
    "pareto_linea": "#FF1E7A",     # Fucsia vibrante
    "pareto_puntos": "#FF5CA8",    # Rosa caramelo
    "cuerda_extremos": "#C77DFF",  # Violeta pastel
    "knee_point": "#9D0252",       # Frambuesa oscuro (alto contraste)
    "sens_baja": "#FFB3C6",        # Rosa pétalo (-10%)
    "sens_alta": "#D88CFF",        # Orquídea suave (+10%)
    "texto": "#4A1533",            # Vino / ciruela oscuro legible
}


# ==============================================================================
# 4. EJECUCIÓN DE PRUEBAS, SANITY CHECKS Y SENSIBILIDAD
# ==============================================================================

if __name__ == "__main__":
    # --- Sanity checks solicitados ---
    check_1 = evaluar_punto(650.0, 0.90)
    check_2 = evaluar_punto(550.0, 0.75)
    check_3 = evaluar_punto(600.0, 0.999999)

    print(
        f"SC1 -> T_in: {check_1['T_in']:.1f} K | eps: {check_1['epsilon']:.2f} | "
        f"X_S: {check_1['X_S']:.4f} | S_out: {check_1['S_out']:.2f} ppm | "
        f"Factible: {check_1['factible']} | Q_horno: {check_1['Q_kJh']:.1f} kJ/h ({check_1['Q_kW']:.2f} kW)"
    )

    print(
        f"SC2 -> T_in: {check_2['T_in']:.1f} K | eps: {check_2['epsilon']:.2f} | "
        f"X_S: {check_2['X_S']:.4f} | S_out: {check_2['S_out']:.2f} ppm | "
        f"Factible: {check_2['factible']} | Q_horno: {check_2['Q_kJh']:.1f} kJ/h ({check_2['Q_kW']:.2f} kW)"
    )

    print(
        f"SC3 -> T_in: {check_3['T_in']:.1f} K | eps: {check_3['epsilon']:.2f} | "
        f"X_S: {check_3['X_S']:.4f} | S_out: {check_3['S_out']:.2f} ppm | "
        f"Factible: {check_3['factible']} | Q_horno: {check_3['Q_kJh']:.1f} kJ/h ({check_3['Q_kW']:.2f} kW)"
    )

    # --- Grid search en malla 40x40 ---
    eje_T = np.linspace(550.0, 650.0, 40)
    eje_eps = np.linspace(0.60, 0.90, 40)

    cuadricula_hds = []
    for t_in_actual in eje_T:
        for eps_actual in eje_eps:
            eval_actual = evaluar_punto(t_in_actual, eps_actual, parametros_base)
            eval_actual["f1_min_azufre"] = 1 - eval_actual["X_S"]
            eval_actual["f2_min_Q"] = eval_actual["Q_kJh"]
            cuadricula_hds.append(eval_actual)

    puntos_validos = [pt for pt in cuadricula_hds if pt["factible"]]

    # --- Frontera de Pareto ---
    frente_no_dominado = []
    for sol_a in puntos_validos:
        dominada_por_otra = False
        for sol_b in puntos_validos:
            no_empeora = (
                sol_b["f1_min_azufre"] <= sol_a["f1_min_azufre"]
                and sol_b["f2_min_Q"] <= sol_a["f2_min_Q"]
            )
            mejora_estricta = (
                sol_b["f1_min_azufre"] < sol_a["f1_min_azufre"]
                or sol_b["f2_min_Q"] < sol_a["f2_min_Q"]
            )

            if no_empeora and mejora_estricta:
                dominada_por_otra = True
                break

        if not dominada_por_otra:
            frente_no_dominado.append(sol_a)

    frente_no_dominado.sort(key=lambda pt: pt["f1_min_azufre"])

    proporcion_factible = len(puntos_validos) / len(cuadricula_hds)
    print(f"Total puntos malla: {len(cuadricula_hds)}")
    print(f"Puntos factibles: {len(puntos_validos)} ({proporcion_factible:.2%})")
    print(f"Puntos en frontera de Pareto: {len(frente_no_dominado)}")

    # --- Cálculo del knee point ---
    f1_vec = np.array([pt["f1_min_azufre"] for pt in frente_no_dominado])
    f2_vec = np.array([pt["f2_min_Q"] for pt in frente_no_dominado])

    delta_f1 = np.max(f1_vec) - np.min(f1_vec)
    delta_f2 = np.max(f2_vec) - np.min(f2_vec)

    if delta_f1 != 0:
        f1_esc = (f1_vec - np.min(f1_vec)) / delta_f1
    else:
        f1_esc = np.zeros_like(f1_vec)

    if delta_f2 != 0:
        f2_esc = (f2_vec - np.min(f2_vec)) / delta_f2
    else:
        f2_esc = np.zeros_like(f2_vec)

    ext1_x, ext1_y = f1_esc[0], f2_esc[0]
    ext2_x, ext2_y = f1_esc[-1], f2_esc[-1]

    for k_idx in range(len(frente_no_dominado)):
        coord_x = f1_esc[k_idx]
        coord_y = f2_esc[k_idx]

        num_perp = abs((ext2_x - ext1_x) * (ext1_y - coord_y) - (ext1_x - coord_x) * (ext2_y - ext1_y))
        den_perp = np.sqrt((ext2_x - ext1_x) ** 2 + (ext2_y - ext1_y) ** 2)

        distancia_cuerda = (num_perp / den_perp) if den_perp != 0 else 0.0

        frente_no_dominado[k_idx]["f1_norm"] = coord_x
        frente_no_dominado[k_idx]["f2_norm"] = coord_y
        frente_no_dominado[k_idx]["dist_knee"] = distancia_cuerda

    mejor_compromiso = max(frente_no_dominado, key=lambda pt: pt["dist_knee"])

    print(
        f"Knee point -> T_in: {mejor_compromiso['T_in']:.2f} K | eps: {mejor_compromiso['epsilon']:.2f} | "
        f"X_S: {mejor_compromiso['X_S']:.4f} | S_out: {mejor_compromiso['S_out']:.2f} ppm | "
        f"Q_horno: {mejor_compromiso['Q_kJh']:.1f} kJ/h ({mejor_compromiso['Q_kW']:.2f} kW)"
    )

    # --- Rangos globales en la malla ---
    s_out_globales = np.array([item["S_out"] for item in cuadricula_hds])
    q_kjh_globales = np.array([item["Q_kJh"] for item in cuadricula_hds])
    q_kw_globales = np.array([item["Q_kW"] for item in cuadricula_hds])

    print(f"Rango S_out (malla): {np.min(s_out_globales):.2f} a {np.max(s_out_globales):.2f} ppm")
    print(f"Rango Q_horno (malla kJ/h): {np.min(q_kjh_globales):.1f} a {np.max(q_kjh_globales):.1f}")
    print(f"Rango Q_horno (malla kW): {np.min(q_kw_globales):.2f} a {np.max(q_kw_globales):.2f}")

    # --- Análisis de sensibilidad ±10% en el knee point ---
    t_knee = mejor_compromiso["T_in"]
    eps_knee = mejor_compromiso["epsilon"]
    k0_nominal = calcular_k0(parametros_base["Ea"], parametros_base["tau"], parametros_base["R"])

    lista_sensibilidad = ["m_dot", "Cp", "Ea", "k0", "tau"]

    for var_sens in lista_sensibilidad:
        for mult, rotulo in [(0.90, "-10%"), (1.10, "+10%")]:
            p_mod = parametros_base.copy()
            k0_mod = k0_nominal

            if var_sens == "k0":
                k0_mod = k0_nominal * mult
            else:
                p_mod[var_sens] = p_mod[var_sens] * mult

            k_sens = calcular_k(t_knee, k0_mod, p_mod["Ea"], p_mod["R"])
            X_sens = calcular_conversion(k_sens, p_mod["tau"])
            S_sens = calcular_azufre_salida(p_mod["S_in"], X_sens)
            T_efl_sens = calcular_t_efluente(t_knee, X_sens)
            T_int_sens = calcular_t_intercambiador(T_efl_sens, eps_knee, p_mod["T_alim"])
            Q_kJh_sens, Q_kW_sens = calcular_q_horno(p_mod["m_dot"], p_mod["Cp"], t_knee, T_int_sens)

            print(
                f"{var_sens:6s} ({rotulo}) -> S_out: {S_sens:.3f} ppm | "
                f"Q_horno: {Q_kJh_sens:.1f} kJ/h ({Q_kW_sens:.2f} kW)"
            )

    # --- Exploración de S_in en el rango [450, 550] ppm ---
    for s_in_nivel in [450.0, 500.0, 550.0]:
        p_azufre = parametros_base.copy()
        p_azufre["S_in"] = s_in_nivel
        eval_azufre = evaluar_punto(t_knee, eps_knee, p_azufre)
        print(
            f"S_in = {s_in_nivel:.0f} ppm -> S_out en knee: {eval_azufre['S_out']:.3f} ppm | "
            f"Factible: {eval_azufre['factible']}"
        )