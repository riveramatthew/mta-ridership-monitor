"""Dashboard:  streamlit run dashboard.py"""
import json

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from pipeline import config

LINE = "#257de0"
MUTED = "#a9a8a2"
NAMES = {
    "Subway": "Subway", "Bus": "Bus", "LIRR": "Long Island Rail Road",
    "MNR": "Metro-North Railroad", "SIR": "Staten Island Railway",
    "AAR": "Access-A-Ride", "BT": "Bridges and Tunnels",
    "CBD Entries": "Central Business District entries",
    "CRZ Entries": "Congestion Relief Zone entries",
}
LABELS = {"pass": "✅ Pass", "info": "ℹ️ Documented",
          "warning": "⚠️ Warning", "critical": "⛔ Critical"}

st.set_page_config(page_title="MTA Ridership Data Quality Monitor", layout="wide")


@st.cache_data
def load(modified):  # `modified` changes when the file does, which clears the cache
    df = pd.read_parquet(config.CURATED_FILE)
    df["count"] = df["count"].astype("float")
    # All 7 days must have a count, so gaps stay visible.
    df["average"] = df.groupby("mode")["count"].transform(
        lambda s: s.rolling(7, min_periods=7).mean())
    return df


def line_chart(data, height, show_daily):
    fig = go.Figure()
    if show_daily:
        fig.add_scatter(x=data["date"], y=data["count"], name="Daily",
                        line={"color": MUTED, "width": 1},
                        hovertemplate="%{y:,.0f}")
    fig.add_scatter(x=data["date"], y=data["average"], name="7-day average",
                    line={"color": LINE, "width": 2}, hovertemplate="%{y:,.0f}")
    fig.update_layout(height=height, hovermode="x unified", showlegend=show_daily,
                      margin={"l": 0, "r": 0, "t": 10, "b": 0},
                      legend={"orientation": "h", "y": 1.1})
    fig.update_yaxes(rangemode="tozero", tickformat="~s", nticks=5)
    fig.update_xaxes(showgrid=False, nticks=5 if not show_daily else 10)
    return fig


st.title("MTA Ridership Data Quality Monitor")
if not config.CURATED_FILE.exists():
    st.info("No data yet. Run `python -m pipeline.run` first.")
    st.stop()

df = load(config.CURATED_FILE.stat().st_mtime)
report = json.loads(config.REPORT_FILE.read_text())
checks = report["checks"]
st.caption(f"Source: data.ny.gov, dataset {config.DATASET_ID}. "
           f"Last run {report['run_at'][:16].replace('T', ' ')} UTC. "
           "Independent project, not an official MTA product.")
if not report["published"]:
    st.error("The last run failed a critical check. The charts show the last good data.")

ridership, quality = st.tabs(["Ridership", "Data quality"])

with ridership:
    left, right = st.columns(2)
    mode = left.selectbox("Mode", list(NAMES), format_func=NAMES.get)
    first, last = df["date"].min().date(), df["date"].max().date()
    start_default = max(first, (pd.Timestamp(last) - pd.DateOffset(years=1)).date())
    picked = right.date_input("Dates", (start_default, last), first, last)
    if len(picked) != 2:
        st.stop()
    view = df[df["date"].between(*map(pd.Timestamp, picked))]
    one = view[view["mode"] == mode]
    st.subheader(NAMES[mode])
    st.plotly_chart(line_chart(one, 360, True), width="stretch")
    with st.expander("View as a table"):
        st.dataframe(one[["date", "count", "average"]].sort_values(
            "date", ascending=False), hide_index=True)

    st.subheader("All modes, 7-day average")
    st.caption("Each chart has its own scale. Compare shapes, not heights.")
    columns = st.columns(3)
    for i, (code, name) in enumerate(NAMES.items()):
        with columns[i % 3]:
            st.markdown(f"**{name}**")
            st.plotly_chart(line_chart(view[view["mode"] == code], 180, False),
                            width="stretch", key=code)

with quality:
    a, b, c, d = st.columns(4)
    a.metric("Critical", sum(x["status"] == "critical" for x in checks))
    b.metric("Warnings", sum(x["status"] == "warning" for x in checks))
    c.metric("Missing counts", int(df["count"].isna().sum()))
    d.metric("Counts revised last run", report["counts_revised"])

    st.subheader("Checks")
    st.dataframe(pd.DataFrame([{"Status": LABELS[x["status"]], "Check": x["check"],
                                "Result": x["message"]} for x in checks]),
                 hide_index=True, width="stretch")
    for x in checks:
        if x["details"]:
            with st.expander(f"Details: {x['check']}"):
                st.write(x["details"])

    st.subheader("Freshness by mode")
    st.caption("Age is measured from the last date with a real count, "
               "not the last row.")
    st.dataframe(pd.DataFrame([{
        "Status": LABELS[f["status"]], "Mode": NAMES[f["mode"]],
        "Last count": f["last_count"], "Last row": f["last_row"],
        "Days old": f["days_old"]} for f in report["freshness"]]),
        hide_index=True, width="stretch")

    st.subheader("Missing counts by mode")
    gaps = df[df["count"].isna()].groupby("mode")["date"].agg(["size", "min", "max"])
    st.dataframe(gaps.rename(columns={"size": "Missing", "min": "First", "max": "Last"}),
                 column_config={k: st.column_config.DateColumn() for k in ("First", "Last")})
