"""Equity dashboard: check-ins, classifications and GP confirmation by deprivation quintile and by specialty."""

import common
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from waitwatch import flagging as fl
from waitwatch import scoring as sc

common.page_header(
    "Equity dashboard",
    "Who checks in, how the scoring engine classifies them, and how often GPs confirm a flag, by deprivation "
    "quintile (1 = most deprived, 5 = least deprived) and by specialty.",
)

bank = common.bank()
data = common.current_data()


def short(k: str) -> str:
    """Short specialty name for chart axes, e.g. "Orthopaedics (hip, knee, back)" -> "Orthopaedics"."""
    return bank.specialties[k].label["en"].split(" (")[0]


patients = data["patients"]

# --- filters ---------------------------------------------------------------
f1, f2, f3 = st.columns(3)
trusts = f1.multiselect("Trust", sorted(patients["trust"].unique()), placeholder="All trusts")
channels = f2.multiselect("Channel", sorted(patients["channel"].unique()), placeholder="All channels")
specs = f3.multiselect("Specialty", list(bank.specialties), format_func=short,
                       placeholder="All specialties")
sel = patients
if trusts:
    sel = sel[sel["trust"].isin(trusts)]
if channels:
    sel = sel[sel["channel"].isin(channels)]
if specs:
    sel = sel[sel["specialty"].isin(specs)]
ids = set(sel["patient_id"])
info = sel.set_index("patient_id")[["deprivation_quintile", "specialty"]]
ck = data["checkins"][data["checkins"]["patient_id"].isin(ids)].join(info, on="patient_id")
cl = data["classifications"][data["classifications"]["patient_id"].isin(ids)].join(info, on="patient_id")
rv = data["reviews"][data["reviews"]["patient_id"].isin(ids)].join(info, on="patient_id")
latest = common.latest_classifications(data)
latest = latest[latest["patient_id"].isin(ids)]


def summary(group_col: str, keys: list) -> pd.DataFrame:
    """One row per group: response, classifications (patients ever reaching each), flags and confirmation."""
    rows = []
    for k in keys:
        pts = sel[sel[group_col] == k]
        c, r, cls = ck[ck[group_col] == k], rv[rv[group_col] == k], cl[cl[group_col] == k]
        offered = c[c["week"] > 0]
        flags = len(r)
        confirmed = int((r["status"] == fl.REVIEW_CONFIRMED).sum())
        ever = cls.groupby("status")["patient_id"].nunique()
        row = {
            "group": k,
            "Patients": len(pts),
            "Check-ins answered (%)": 100 * offered["answered"].mean() if len(offered) else float("nan"),
            "Flag rate (per 100 patients)": 100 * flags / len(pts) if len(pts) else float("nan"),
            "Flags": flags,
            "Confirmed": confirmed,
            "Not confirmed": int((r["status"] == fl.REVIEW_NOT_CONFIRMED).sum()),
            "Pending": int((r["status"] == fl.REVIEW_PENDING).sum()),
            "Confirmation rate (%)": 100 * confirmed / flags if flags else float("nan"),
        }
        for s in sc.STATUSES:
            row[f"Ever {common.STATUS_LABELS[s].lower()}"] = int(ever.get(s, 0))
        rows.append(row)
    return pd.DataFrame(rows)


by_q = summary("deprivation_quintile", [1, 2, 3, 4, 5])
by_s = summary("specialty", [s for s in bank.specialties if s in set(sel["specialty"])])
by_s["group"] = by_s["group"].map(short)

k = st.columns(5)
k[0].metric("Synthetic patients", len(sel))
k[1].metric("Flags for GP review", int(by_q["Flags"].sum()))
k[2].metric("Pending GP review", int(by_q["Pending"].sum()))
tot = by_q["Flags"].sum()
k[3].metric("Confirmation rate", f"{100 * by_q['Confirmed'].sum() / tot:.0f}%" if tot else "—")
k[4].metric("Red-flag reports", int(latest["patient_id"].isin(cl.loc[cl["status"] == sc.URGENT_SELF_REFER, "patient_id"]).sum()))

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

# Classification mix: each patient's latest status, by quintile and by specialty
st.markdown("#### Classification by group")
st.caption("Each patient counted once, by their latest classification.")
c1, c2 = st.columns(2)
for col, group_col, axis, title, mapper in [
    (c1, "deprivation_quintile", quintile_axis, "Latest classification by quintile", None),
    (c2, "specialty", dict(title=None), "Latest classification by specialty", short),
]:
    mix = latest.groupby([group_col, "status"]).size().unstack(fill_value=0).reindex(columns=list(sc.STATUSES), fill_value=0)
    share = 100 * mix.div(mix.sum(axis=1), axis=0)
    xs = [mapper(x) for x in share.index] if mapper else list(share.index)
    fig = go.Figure([
        go.Bar(name=common.STATUS_LABELS[s], x=xs, y=share[s], marker_color=common.STATUS_COLORS[s],
               customdata=mix[s], hovertemplate="%{x}: %{y:.0f}% (%{customdata} patients)<extra>" + common.STATUS_LABELS[s] + "</extra>")
        for s in sc.STATUSES
    ])
    fig.update_layout(barmode="stack", xaxis=axis, yaxis_title="Share of patients (%)", yaxis_range=[0, 100])
    with col:
        st.plotly_chart(common.label_chart(fig, title), width="stretch")

st.markdown("#### Flags and GP confirmation")
c3, c4 = st.columns(2)
with c3:
    fig = go.Figure([
        go.Bar(name="Flag rate (per 100 patients)", x=by_q["group"], y=by_q["Flag rate (per 100 patients)"],
               marker_color=common.COLOR_ON, text=by_q["Flag rate (per 100 patients)"].round(0), textposition="outside"),
    ])
    fig.update_layout(xaxis=quintile_axis, yaxis_title="Flags per 100 patients")
    st.plotly_chart(common.label_chart(fig, "Flag rate by quintile"), width="stretch")
with c4:
    fig = go.Figure(go.Bar(x=by_q["group"], y=by_q["Confirmation rate (%)"], marker_color="#d4351c",
                           text=by_q["Confirmation rate (%)"].round(0), textposition="outside"))
    fig.update_layout(xaxis=quintile_axis, yaxis_title="Confirmed ÷ all flags (%)", yaxis_range=[0, 100])
    st.plotly_chart(common.label_chart(fig, "GP confirmation rate by quintile"), width="stretch")

c5, c6 = st.columns(2)
with c5:
    fig = go.Figure([
        go.Bar(name="Flag rate (per 100 patients)", x=by_s["group"], y=by_s["Flag rate (per 100 patients)"], marker_color=common.COLOR_ON),
        go.Bar(name="Confirmation rate (%)", x=by_s["group"], y=by_s["Confirmation rate (%)"], marker_color="#d4351c"),
    ])
    fig.update_layout(barmode="group", yaxis_title="Per 100 patients / %")
    st.plotly_chart(common.label_chart(fig, "Flag rate and confirmation rate by specialty"), width="stretch")
with c6:
    fig = go.Figure(go.Bar(x=by_q["group"], y=by_q["Check-ins answered (%)"], marker_color=common.COLOR_ON,
                           text=by_q["Check-ins answered (%)"].round(0), textposition="outside"))
    fig.update_layout(xaxis=quintile_axis, yaxis_title="Check-ins answered (%)", yaxis_range=[0, 100])
    st.plotly_chart(common.label_chart(fig, "Check-in response by quintile"), width="stretch")

st.markdown("#### By quintile")
st.dataframe(by_q.rename(columns={"group": "Quintile"}).round(1), hide_index=True, width="stretch")
st.markdown("#### By specialty")
st.dataframe(by_s.rename(columns={"group": "Specialty"}).round(1), hide_index=True, width="stretch")
st.caption(
    f"Specialty mix: {data['specialty_mix_source']}. Population figures behind these numbers (quintile split, "
    "channel use, response rates, deterioration patterns) are PLACEHOLDERS in config/settings.yaml. Differences "
    "between groups here come from those made-up inputs and say nothing about Northern Ireland."
)

common.page_footer()
