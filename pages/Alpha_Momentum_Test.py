"""Page de test isolée du score Alpha Momentum V1."""
import io
import pandas as pd
import streamlit as st

from alpha_momentum_v1 import build_alpha_momentum_features

st.title("Alpha Momentum V1 — laboratoire")
st.caption("Page expérimentale indépendante : aucun ordre transmis et aucune modification du score Atlantique V2.2.")
st.warning(
    "Prototype de recherche. Le benchmark STOXX Europe 600 n'est pas fourni dans l'archive : "
    "^STOXX50E est proposé comme proxy provisoire. Ne pas utiliser ce classement seul pour investir."
)

prices = st.session_state.get("selector_prices")
if prices is None or not isinstance(prices, pd.DataFrame) or prices.empty:
    raw = st.session_state.get("market_raw")
    if raw is not None and isinstance(raw, pd.DataFrame) and not raw.empty:
        try:
            from engine import prepare_prices
            prices = prepare_prices(raw)
        except Exception as exc:
            st.error(f"Impossible de préparer les cours déjà chargés : {exc}")
            prices = None

uploaded = st.file_uploader(
    "Ou importer un historique CSV (ticker,date,open,high,low,close,volume)",
    type=["csv"], key="alpha_momentum_prices_upload"
)
if uploaded is not None:
    try:
        prices = pd.read_csv(uploaded)
    except Exception as exc:
        st.error(f"Lecture du CSV impossible : {exc}")
        prices = None

if prices is None or prices.empty:
    st.info("Aucun historique n'est actuellement disponible. Va dans Marchés & scanner, charge les cours, puis reviens ici. Tu peux aussi importer un CSV historique.")
    st.stop()

prices = prices.copy()
prices.columns = [str(c).strip().lower() for c in prices.columns]
if "ticker" not in prices.columns and "symbol" in prices.columns:
    prices = prices.rename(columns={"symbol": "ticker"})
benchmarks = sorted(prices.loc[prices.ticker.astype(str).str.startswith("^"), "ticker"].dropna().astype(str).unique()) if "ticker" in prices else []
if not benchmarks:
    st.error("Aucun indice de référence (ticker commençant par ^) n'est présent dans cet historique. Ajoute l'indice de référence au CSV.")
    st.stop()
default_bench = "^STOXX50E" if "^STOXX50E" in benchmarks else benchmarks[0]
benchmark = st.selectbox("Indice de référence (proxy provisoire)", benchmarks, index=benchmarks.index(default_bench))

if st.button("Calculer Alpha Momentum V1", type="primary", use_container_width=True):
    with st.spinner("Calcul des indicateurs et du classement..."):
        try:
            st.session_state["alpha_momentum_features"] = build_alpha_momentum_features(prices, benchmark=benchmark)
            st.session_state["alpha_momentum_benchmark"] = benchmark
            st.session_state["alpha_momentum_error"] = None
        except Exception as exc:
            st.session_state["alpha_momentum_error"] = str(exc)
            st.session_state.pop("alpha_momentum_features", None)

if st.session_state.get("alpha_momentum_error"):
    st.error(st.session_state["alpha_momentum_error"])
features = st.session_state.get("alpha_momentum_features")
if isinstance(features, pd.DataFrame) and not features.empty:
    if st.session_state.get("alpha_momentum_benchmark") != benchmark:
        st.info("L'indice sélectionné a changé. Clique sur Calculer pour recalculer le classement.")
    latest = (features.sort_values("date").groupby("ticker", as_index=False).tail(1)
              .sort_values("alpha_momentum_score", ascending=False).reset_index(drop=True))
    c1, c2, c3 = st.columns(3)
    c1.metric("Actions analysées", f"{latest.ticker.nunique():,}")
    c2.metric("Historique", f"{pd.to_datetime(features.date).min():%d/%m/%Y} – {pd.to_datetime(features.date).max():%d/%m/%Y}")
    c3.metric("Benchmark", benchmark)
    st.subheader("Classement actuel")
    show_cols = ["ticker", "date", "close", "alpha_momentum_score", "score_coverage_pct", "momentum_state", "alpha252", "alpha756", "relative20", "relative60", "mm20", "mm50", "mm100", "mm200", "tenkan", "kijun", "kumo_top", "volume_ratio", "beta63", "vol63"]
    show_cols = [c for c in show_cols if c in latest.columns]
    st.dataframe(latest[show_cols], use_container_width=True, hide_index=True)
    st.download_button(
        "Télécharger les scores CSV",
        data=latest[show_cols].to_csv(index=False).encode("utf-8-sig"),
        file_name="alpha_momentum_v1_scores.csv", mime="text/csv", use_container_width=True
    )
    st.subheader("Détail d'une action")
    selected = st.selectbox("Titre", latest.ticker.astype(str).tolist())
    row = latest.loc[latest.ticker.astype(str).eq(selected)].iloc[0]
    a, b, c = st.columns(3)
    a.metric("Score Alpha Momentum", f"{row.alpha_momentum_score:.1f}/100" if pd.notna(row.alpha_momentum_score) else "N/D")
    b.metric("Couverture du score", f"{row.score_coverage_pct:.0f}%" if pd.notna(row.score_coverage_pct) else "N/D")
    c.metric("État", str(row.momentum_state))
    detail_cols = [c for c in ["alpha252", "alpha756", "beta63", "vol63", "relative20", "relative60", "mm20", "mm50", "mm100", "mm200", "tenkan", "kijun", "senkou_a_visible", "senkou_b_visible", "volume_ratio"] if c in row.index]
    detail = pd.DataFrame({"Indicateur": detail_cols, "Valeur": [row[c] for c in detail_cols]})
    st.dataframe(detail, use_container_width=True, hide_index=True)
    st.caption("Les alpha sont des estimations historiques annualisées par régression glissante, pas des prévisions. Le score est transversal à chaque date. Les rendements sont calculés à partir des cours fournis, sans modélisation des dividendes distincte, spreads ni exécutions.")
else:
    st.info("Charge les cours dans le scanner ou importe un CSV, puis clique sur Calculer Alpha Momentum V1.")
