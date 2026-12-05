"""Simulation: run a synthetic waiting list forward two years, check-ins ON vs OFF."""

import common
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from waitwatch.simulation import run_simulation, sensitivity, summarise

common.page_header(
    "Simulation: check-ins ON vs OFF",
    "A synthetic orthopaedic waiting list run forward week by week. Same patients, same random world. "
    "The only difference is whether WaitWatch check-ins happen.",
)

s = common.settings()
sim = s["simulation"]

# --- assumptions (sidebar) -------------------------------------------------
with st.sidebar:
    st.header("Assumptions")
    st.caption("Defaults come from config/settings.yaml. Every one is a PLACEHOLDER.")
    n = st.slider("Synthetic patients", 1000, 20000, int(sim["n_patients"]), step=1000)
    weeks = st.slider("Weeks simulated", 26, 156, int(sim["weeks"]), step=26)
    det_mult = st.slider("Deterioration rate (× default)", 0.25, 3.0, 1.0, 0.25,
                         help="Scales the weekly chance that a patient starts to deteriorate.")
    resp_mult = st.slider("Response rate (× default)", 0.25, 1.5, 1.0, 0.05,
                          help="Scales every channel's chance of answering a scheduled check-in (capped at 100%).")
    interval = st.slider("Weeks between scheduled check-ins", 4, 26, int(s["checkins"]["interval_weeks"]))
    usual = st.slider("Usual care: weekly chance a deteriorated patient is noticed", 0.01, 0.20,
                      float(sim["usual_care_weekly_detection_prob"]), 0.01)
    seed = st.number_input("Random seed", value=int(sim["seed"]), step=1)


@st.cache_data(show_spinner="Running the simulation…")
def cached_run(n, weeks, det_mult, resp_mult, interval, usual, seed):
    return run_simulation(
        n_patients=n, weeks=weeks, deterioration_multiplier=det_mult, response_multiplier=resp_mult,
        interval_weeks=interval, usual_care_prob=usual, seed=seed,
    )


results = cached_run(n, weeks, det_mult, resp_mult, interval, usual, int(seed))
summary = summarise(results)
overall = summary.iloc[-1]
by_q = summary.iloc[:-1]

# --- headline --------------------------------------------------------------
k = st.columns(3) + st.columns(3)  # two rows, so labels never break mid-word
k[0].metric("Truly deteriorated", f"{int(overall['truly_deteriorated']):,}",
            help="True score fell by at least the drop threshold while waiting.")
k[1].metric("Flagged by check-ins", f"{overall['pct_flagged']:.0f}%")
k[2].metric("Median weeks to notice: OFF", f"{overall['median_weeks_to_detect_off']:.0f}")
k[3].metric("Median weeks to notice: ON", f"{overall['median_weeks_to_detect_on']:.0f}",
            delta=f"{overall['median_weeks_to_detect_on'] - overall['median_weeks_to_detect_off']:+.0f} weeks",
            delta_color="inverse")
k[4].metric("Flags with no true deterioration", f"{int(overall['flags_without_true_deterioration']):,}",
            help="Extra GP review workload: noise, or patients already below the absolute threshold at baseline.")
st.caption(
    "**OFF** = deterioration is only noticed by usual care (e.g. the patient happens to see their GP). "
    "**ON** = noticed by usual care or a WaitWatch flag, whichever comes first. Weeks are counted from when "
    "true deterioration began."
)

quintile_axis = dict(title="Deprivation quintile (1 = most deprived)")
c1, c2 = st.columns(2)
with c1:
    fig = go.Figure([
        go.Bar(name="Check-ins OFF", x=by_q["quintile"], y=by_q["pct_detected_off"], marker_color=common.COLOR_OFF),
        go.Bar(name="Check-ins ON", x=by_q["quintile"], y=by_q["pct_detected_on"], marker_color=common.COLOR_ON),
    ])
    fig.update_layout(barmode="group", xaxis=quintile_axis, yaxis_title="% of truly deteriorated noticed",
                      yaxis_range=[0, 100])
    st.plotly_chart(common.label_chart(fig, "Deterioration noticed before treatment"), width="stretch")
with c2:
    fig = go.Figure([
        go.Bar(name="Check-ins OFF", x=by_q["quintile"], y=by_q["median_weeks_to_detect_off"],
               marker_color=common.COLOR_OFF),
        go.Bar(name="Check-ins ON", x=by_q["quintile"], y=by_q["median_weeks_to_detect_on"],
               marker_color=common.COLOR_ON),
    ])
    fig.update_layout(barmode="group", xaxis=quintile_axis, yaxis_title="Median weeks from deterioration")
    st.plotly_chart(common.label_chart(fig, "How long until it is noticed"), width="stretch")

# Cumulative share noticed by weeks since deterioration
det = results[results["true_det_week"].notna()]
horizon = np.arange(0, 53)
off_lag = (det["usual_care_week"] - det["true_det_week"]).to_numpy()
on_lag = (det[["flag_week", "usual_care_week"]].min(axis=1) - det["true_det_week"]).to_numpy()
cum = pd.DataFrame({
    "weeks": horizon,
    "OFF": [100 * np.mean(off_lag <= h) for h in horizon],
    "ON": [100 * np.mean(on_lag <= h) for h in horizon],
})
fig = go.Figure([
    go.Scatter(x=cum["weeks"], y=cum["OFF"], name="Check-ins OFF", line=dict(color=common.COLOR_OFF, width=3)),
    go.Scatter(x=cum["weeks"], y=cum["ON"], name="Check-ins ON", line=dict(color=common.COLOR_ON, width=3)),
])
fig.update_layout(xaxis_title="Weeks since true deterioration began", yaxis_title="% noticed", yaxis_range=[0, 100])
st.plotly_chart(common.label_chart(fig, "Share of deteriorated patients noticed over time"), width="stretch")

st.markdown("#### Results by quintile")
nice = summary.rename(columns={
    "quintile": "Quintile", "patients": "Patients", "truly_deteriorated": "Truly deteriorated",
    "flagged_by_checkins": "Flagged", "pct_flagged": "% flagged", "median_weeks_to_flag": "Median weeks to flag",
    "pct_detected_off": "% noticed OFF", "median_weeks_to_detect_off": "Median weeks OFF",
    "pct_detected_on": "% noticed ON", "median_weeks_to_detect_on": "Median weeks ON",
    "flags_without_true_deterioration": "Flags w/o true deterioration", "response_rate_pct": "Response rate %",
    "human_reviews_per_100": "Human reviews per 100",
})
st.dataframe(nice.round(1), hide_index=True, width="stretch")
st.caption("Synthetic data — illustrative only. Every input is a placeholder; see docs/assumptions.md.")

# --- sensitivity -----------------------------------------------------------
st.divider()
st.markdown("### Sensitivity: deterioration rate × response rate")
st.caption(
    f"Re-runs the simulation ({sim['sensitivity']['n_patients']:,} patients each) over a grid of multipliers. "
    "Other sliders above still apply."
)


@st.cache_data(show_spinner="Running the sensitivity grid…")
def cached_sensitivity(weeks, interval, usual, seed):
    return sensitivity(weeks=weeks, interval_weeks=interval, usual_care_prob=usual, seed=seed)


if st.toggle("Show sensitivity grid", value=True):
    grid = cached_sensitivity(weeks, interval, usual, int(seed))
    g1, g2 = st.columns(2)
    for col, metric, title, scale in [
        (g1, "pct_flagged", "% of truly deteriorated patients flagged", "Blues"),
        (g2, "median_weeks_saved", "Median weeks saved (OFF − ON)", "Greens"),
    ]:
        pivot = grid.pivot(index="deterioration_multiplier", columns="response_multiplier", values=metric)
        fig = go.Figure(go.Heatmap(
            z=pivot.values, x=[f"{c:g}×" for c in pivot.columns], y=[f"{r:g}×" for r in pivot.index],
            colorscale=scale, text=np.round(pivot.values, 1), texttemplate="%{text}", showscale=False,
        ))
        fig.update_layout(xaxis_title="Response rate multiplier", yaxis_title="Deterioration rate multiplier")
        with col:
            st.plotly_chart(common.label_chart(fig, title), width="stretch")

common.page_footer()
