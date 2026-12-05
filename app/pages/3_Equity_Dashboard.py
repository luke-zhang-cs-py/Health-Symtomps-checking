"""Equity dashboard: check-ins, flags and GP confirmation by deprivation quintile."""

import common
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from waitwatch import flagging as fl

common.page_header(
    "Equity dashboard",
    "Who checks in, who gets flagged, and how often GPs confirm the flag, by deprivation quintile "
    "(1 = most deprived, 5 = least deprived).",
)

data = common.current_data()
patients = data["patients"]
checkins = data["checkins"]
reviews = data["reviews"]

# --- filters ---------------------------------------------------------------
f1, f2 = st.columns(2)
trusts = f1.multiselect("Trust", sorted(patients["trust"].unique()), placeholder="All trusts")
channels = f2.multiselect("Channel", sorted(patients["channel"].unique()), placeholder="All channels")
sel = patients
if trusts:
    sel = sel[sel["trust"].isin(trusts)]
if channels:
    sel = sel[sel["channel"].isin(channels)]
ids = set(sel["patient_id"])
quintile_of = patients.set_index("patient_id")["deprivation_quintile"]
ck = checkins[checkins["patient_id"].isin(ids)].assign(quintile=lambda d: d["patient_id"].map(quintile_of))
rv = reviews[reviews["patient_id"].isin(ids)].assign(quintile=lambda d: d["patient_id"].map(quintile_of))

# --- the table -------------------------------------------------------------
rows = []
for qn in range(1, 6):
    pts = sel[sel["deprivation_quintile"] == qn]
    c = ck[ck["quintile"] == qn]
    r = rv[rv["quintile"] == qn]
    sched = c[c["scheduled"]]
    flags = len(r)
    confirmed = int((r["status"] == fl.REVIEW_CONFIRMED).sum())
    rows.append(
        {
            "Quintile": qn,
            "Patients": len(pts),
            "Scheduled check-ins answered (%)": 100 * sched["answered"].mean() if len(sched) else float("nan"),
            "Check-ins per patient": c["answered"].sum() / len(pts) if len(pts) else float("nan"),
            "Flags": flags,
            "Flag rate (per 100 patients)": 100 * flags / len(pts) if len(pts) else float("nan"),
            "Confirmed": confirmed,
            "Not confirmed": int((r["status"] == fl.REVIEW_NOT_CONFIRMED).sum()),
            "Pending": int((r["status"] == fl.REVIEW_PENDING).sum()),
            "Confirmation rate (%)": 100 * confirmed / flags if flags else float("nan"),
        }
    )
table = pd.DataFrame(rows)

k = st.columns(4)
k[0].metric("Synthetic patients", len(sel))
k[1].metric("Flags", int(table["Flags"].sum()))
k[2].metric("Pending GP review", int(table["Pending"].sum()))
tot_flags = table["Flags"].sum()
k[3].metric("Confirmation rate", f"{100 * table['Confirmed'].sum() / tot_flags:.0f}%" if tot_flags else "—")

st.warning(
    "**How to read flag rate against confirmation rate**\n\n"
    "- **High flag rate + low confirmation rate**: many flags that GPs don't confirm. This can suggest "
    "*gaming* (people reporting worse to try to be seen sooner) or thresholds set too sensitively for that group.\n"
    "- **Low flag rate + high confirmation rate**: few flags, but those that come in are nearly always real. "
    "This can suggest *under-reporting*: people who are deteriorating but not checking in or not reporting it.\n\n"
    "Confirmation rate = confirmed flags ÷ all flags, so pending flags count against it. "
    "These are patterns to investigate, not conclusions.",
    icon="🔎",
)

quintile_axis = dict(title="Deprivation quintile (1 = most deprived)", tickmode="array", tickvals=[1, 2, 3, 4, 5])

c1, c2 = st.columns(2)
with c1:
    fig = go.Figure(
        go.Bar(x=table["Quintile"], y=table["Flag rate (per 100 patients)"], marker_color=common.COLOR_ON,
               text=table["Flag rate (per 100 patients)"].round(0), textposition="outside")
    )
    fig.update_layout(xaxis=quintile_axis, yaxis_title="Flags per 100 patients")
    st.plotly_chart(common.label_chart(fig, "Flag rate by quintile"), width="stretch")
with c2:
    fig = go.Figure(
        go.Bar(x=table["Quintile"], y=table["Confirmation rate (%)"], marker_color="#ca3535",
               text=table["Confirmation rate (%)"].round(0), textposition="outside")
    )
    fig.update_layout(xaxis=quintile_axis, yaxis_title="Confirmed ÷ all flags (%)", yaxis_range=[0, 100])
    st.plotly_chart(common.label_chart(fig, "GP confirmation rate by quintile"), width="stretch")

c3, c4 = st.columns(2)
with c3:
    fig = go.Figure(
        go.Bar(x=table["Quintile"], y=table["Scheduled check-ins answered (%)"], marker_color=common.COLOR_ON,
               text=table["Scheduled check-ins answered (%)"].round(0), textposition="outside")
    )
    fig.update_layout(xaxis=quintile_axis, yaxis_title="Scheduled check-ins answered (%)", yaxis_range=[0, 100])
    st.plotly_chart(common.label_chart(fig, "Check-in response by quintile"), width="stretch")
with c4:
    mix = sel.groupby(["deprivation_quintile", "channel"]).size().rename("n").reset_index()
    mix["share"] = 100 * mix["n"] / mix.groupby("deprivation_quintile")["n"].transform("sum")
    fig = px.bar(
        mix, x="deprivation_quintile", y="share", color="channel",
        category_orders={"channel": ["web", "sms", "phone", "pharmacy"]},
        color_discrete_sequence=["#1d70b8", "#5694ca", "#f47738", "#a8a8a8"],
        labels={"share": "Share of patients (%)", "deprivation_quintile": "", "channel": "Channel"},
    )
    fig.update_layout(xaxis=quintile_axis)
    st.plotly_chart(common.label_chart(fig, "Check-in channel by quintile"), width="stretch")

st.markdown("#### By quintile")
st.dataframe(table.round(1), hide_index=True, width="stretch")
st.caption(
    "Population figures behind these numbers (quintile split, channel use, response and deterioration rates) are "
    "PLACEHOLDERS in config/settings.yaml. The differences between quintiles here come from those made-up "
    "inputs and say nothing about Northern Ireland."
)

common.page_footer()
