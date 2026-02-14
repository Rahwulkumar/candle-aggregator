import sys
import os
import subprocess

# ── Self-launcher: allows `python app.py` to work ────────────────────────────
if __name__ == "__main__" and "STREAMLIT_RUNNING" not in os.environ:
    os.environ["STREAMLIT_RUNNING"] = "1"
    subprocess.run([sys.executable, "-m", "streamlit", "run", os.path.abspath(__file__)])
    sys.exit()

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import re

# ── Page config ───────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="Candle Aggregator",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# ── Custom CSS — TradingView dark theme ───────────────────────────────────────

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600&family=Inter:wght@300;400;500;600&display=swap');

/* Full dark background */
html, body, [data-testid="stAppViewContainer"], [data-testid="stApp"] {
    background-color: #131722 !important;
    color: #d1d4dc !important;
    font-family: 'Inter', sans-serif;
}

[data-testid="stHeader"] { background-color: #131722 !important; }
[data-testid="stSidebar"] { background-color: #1e222d !important; }
section[data-testid="stMain"] { background-color: #131722 !important; }

/* Hide streamlit branding */
#MainMenu, footer, header { visibility: hidden; }
.stDeployButton { display: none; }

/* Top bar */
.top-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 14px 24px;
    background: #1e222d;
    border-bottom: 1px solid #2a2e39;
    margin: -1rem -1rem 1.5rem -1rem;
}
.logo {
    font-family: 'JetBrains Mono', monospace;
    font-size: 18px;
    font-weight: 600;
    color: #d1d4dc;
    letter-spacing: -0.5px;
}
.logo span { color: #2962ff; }

/* Stat cards */
.stats-row {
    display: flex;
    gap: 1px;
    background: #2a2e39;
    border-radius: 8px;
    overflow: hidden;
    margin-bottom: 16px;
}
.stat-card {
    flex: 1;
    background: #1e222d;
    padding: 12px 18px;
    text-align: center;
}
.stat-label {
    font-size: 10px;
    font-family: 'JetBrains Mono', monospace;
    color: #555a66;
    text-transform: uppercase;
    letter-spacing: 1px;
    margin-bottom: 4px;
}
.stat-value {
    font-size: 16px;
    font-family: 'JetBrains Mono', monospace;
    font-weight: 600;
    color: #d1d4dc;
}
.stat-value.green { color: #26a69a; }
.stat-value.red { color: #ef5350; }

/* Upload area */
[data-testid="stFileUploader"] {
    background: #1e222d !important;
    border: 1.5px dashed #2a2e39 !important;
    border-radius: 10px !important;
    padding: 8px !important;
}
[data-testid="stFileUploader"]:hover {
    border-color: #2962ff !important;
}
[data-testid="stFileUploaderDropzone"] {
    background: transparent !important;
    color: #9598a1 !important;
}

/* Input fields */
[data-testid="stTextInput"] input {
    background: #1e222d !important;
    border: 1px solid #2a2e39 !important;
    border-radius: 6px !important;
    color: #d1d4dc !important;
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 14px !important;
}
[data-testid="stTextInput"] input:focus {
    border-color: #2962ff !important;
    box-shadow: 0 0 0 2px rgba(41,98,255,0.15) !important;
}

/* Button */
.stButton > button {
    background: #2962ff !important;
    color: white !important;
    border: none !important;
    border-radius: 6px !important;
    font-family: 'Inter', sans-serif !important;
    font-weight: 600 !important;
    font-size: 14px !important;
    padding: 10px 28px !important;
    width: 100% !important;
    transition: background 0.2s !important;
}
.stButton > button:hover {
    background: #1a4fd6 !important;
}

/* Labels */
[data-testid="stTextInput"] label,
[data-testid="stFileUploader"] label {
    color: #9598a1 !important;
    font-size: 11px !important;
    font-family: 'JetBrains Mono', monospace !important;
    text-transform: uppercase !important;
    letter-spacing: 0.8px !important;
}

/* Info / warning messages */
[data-testid="stInfo"], .stAlert {
    background: #1e222d !important;
    border-color: #2962ff !important;
    color: #9598a1 !important;
}

/* Divider */
hr { border-color: #2a2e39 !important; }

/* Scrollbar */
::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: #131722; }
::-webkit-scrollbar-thumb { background: #2a2e39; border-radius: 3px; }
</style>
""", unsafe_allow_html=True)


# ── Helpers ───────────────────────────────────────────────────────────────────

def parse_timeframe(text):
    text = text.strip().lower()
    if re.fullmatch(r"[\d.]+", text):
        return float(text) * 60
    m = re.fullmatch(r"(\d+):(\d+)", text)
    if m:
        return int(m.group(1)) * 60 + int(m.group(2))
    minutes = re.search(r"([\d.]+)\s*min", text)
    seconds = re.search(r"([\d.]+)\s*sec", text)
    total = 0
    if minutes:
        total += float(minutes.group(1)) * 60
    if seconds:
        total += float(seconds.group(1))
    if total > 0:
        return total
    return None


def load_csv(file):
    df = pd.read_csv(file)
    df.columns = [c.strip().lower() for c in df.columns]
    time_col = next((c for c in df.columns if c in ("time", "timestamp", "date", "datetime")), None)
    if time_col is None:
        raise ValueError("No timestamp column found. Expected: time / date / timestamp.")
    col = df[time_col]
    if pd.api.types.is_numeric_dtype(col):
        df["time"] = pd.to_datetime(col, unit="s", utc=True).dt.tz_localize(None)
    else:
        df["time"] = pd.to_datetime(col, infer_datetime_format=True)
    df = df.sort_values("time").reset_index(drop=True)
    rename = {}
    for target in ("open", "high", "low", "close", "volume"):
        match = next((c for c in df.columns if c == target), None)
        if match:
            rename[match] = target
    df = df.rename(columns=rename)
    if "close" not in df.columns:
        price_col = next((c for c in df.columns if c not in ("time",)), None)
        if price_col is None:
            raise ValueError("No price column found.")
        for col_name in ("open", "high", "low", "close"):
            df[col_name] = df[price_col]
    if "volume" not in df.columns:
        df["volume"] = 0
    return df[["time", "open", "high", "low", "close", "volume"]]


def aggregate(df, target_seconds):
    df = df.copy()
    target_seconds = int(target_seconds)
    df["bucket"] = (df["time"].astype("int64") // 1_000_000_000 // target_seconds) * target_seconds
    agg = df.groupby("bucket").agg(
        open=("open", "first"),
        high=("high", "max"),
        low=("low", "min"),
        close=("close", "last"),
        volume=("volume", "sum"),
    ).reset_index()
    agg["time"] = pd.to_datetime(agg["bucket"], unit="s")
    return agg.drop(columns="bucket").reset_index(drop=True)


def format_timeframe_label(target_seconds):
    mins = int(target_seconds // 60)
    secs = int(target_seconds % 60)
    return f"{mins}m {secs}s" if secs else f"{mins}m"


def build_chart(agg_df, label):
    fig = make_subplots(
        rows=2, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.02,
        row_heights=[0.78, 0.22]
    )

    GREEN = "#26a69a"
    RED   = "#ef5350"
    BG    = "#131722"
    GRID  = "#1e222d"
    TEXT  = "#9598a1"

    colors = [GREEN if row.close >= row.open else RED for _, row in agg_df.iterrows()]

    # ── Candlestick ──
    fig.add_trace(
        go.Candlestick(
            x=agg_df["time"],
            open=agg_df["open"],
            high=agg_df["high"],
            low=agg_df["low"],
            close=agg_df["close"],
            name="Price",
            increasing=dict(line=dict(color=GREEN, width=1), fillcolor=GREEN),
            decreasing=dict(line=dict(color=RED,   width=1), fillcolor=RED),
            hoverlabel=dict(
                bgcolor=GRID,
                bordercolor="#2a2e39",
                font=dict(family="JetBrains Mono", size=12, color="#d1d4dc")
            ),
            hovertext=[
                f"<b>{row['time'].strftime('%Y-%m-%d %H:%M')}</b><br>"
                f"O: <b>{row['open']:.4f}</b><br>"
                f"H: <b style='color:{GREEN}'>{row['high']:.4f}</b><br>"
                f"L: <b style='color:{RED}'>{row['low']:.4f}</b><br>"
                f"C: <b>{row['close']:.4f}</b>"
                for _, row in agg_df.iterrows()
            ],
            hoverinfo="text",
        ),
        row=1, col=1
    )

    # ── Volume bars ──
    fig.add_trace(
        go.Bar(
            x=agg_df["time"],
            y=agg_df["volume"],
            name="Volume",
            marker_color=colors,
            marker_opacity=0.7,
            hoverlabel=dict(
                bgcolor=GRID,
                bordercolor="#2a2e39",
                font=dict(family="JetBrains Mono", size=11, color="#d1d4dc")
            ),
            hovertemplate="<b>Vol:</b> %{y:,.0f}<extra></extra>",
        ),
        row=2, col=1
    )

    # ── Layout ──
    fig.update_layout(
        paper_bgcolor=BG,
        plot_bgcolor=BG,
        margin=dict(l=10, r=70, t=40, b=10),
        height=620,
        title=dict(
            text=f"<span style='font-family:JetBrains Mono;font-size:13px;color:#9598a1'>"
                 f"CUSTOM  ·  {label}  ·  {len(agg_df)} bars</span>",
            x=0.01, y=0.99,
            xanchor="left"
        ),
        showlegend=False,
        hovermode="x unified",
        xaxis_rangeslider_visible=False,
        dragmode="pan",
    )

    # Disable zoom on all axes (only pan allowed)
    fig.update_xaxes(fixedrange=False)
    fig.update_yaxes(fixedrange=False)

    # ── Axes styling ──
    axis_style = dict(
        gridcolor=GRID,
        gridwidth=1,
        showgrid=True,
        zeroline=False,
        tickfont=dict(family="JetBrains Mono", size=11, color=TEXT),
        linecolor="#2a2e39",
        showline=True,
    )

    fig.update_xaxes(**axis_style)
    fig.update_yaxes(**axis_style, side="right")

    fig.update_xaxes(
        showspikes=True,
        spikecolor="#2a2e39",
        spikethickness=1,
        spikedash="solid",
        spikemode="across",
    )
    fig.update_yaxes(
        showspikes=True,
        spikecolor="#2a2e39",
        spikethickness=1,
        spikedash="solid",
        row=1, col=1
    )

    return fig


# ── App UI ────────────────────────────────────────────────────────────────────

# Top bar
st.markdown("""
<div class="top-bar">
    <div class="logo">📈 Candle<span>Aggregator</span></div>
    <div style="font-size:11px;color:#555a66;font-family:'JetBrains Mono',monospace;">
        TradingView CSV → Custom Timeframe
    </div>
</div>
""", unsafe_allow_html=True)

# Controls row
col1, col2, col3 = st.columns([2, 1, 1])

with col1:
    uploaded_file = st.file_uploader(
        "CSV FILE",
        type=["csv"],
        help="Export from TradingView as CSV (1s or 5s timeframe)"
    )

with col2:
    tf_input = st.text_input(
        "TIMEFRAME",
        value="22.5",
        placeholder="e.g. 22.5 · 22:30 · 10 min 30 sec",
        help="Enter minutes as decimal (22.5) or mm:ss (22:30) or words (22 min 30 sec)"
    )

with col3:
    st.markdown("<div style='margin-top:26px'></div>", unsafe_allow_html=True)
    generate = st.button("⚡  Generate Chart")

st.markdown("<hr style='margin: 0.5rem 0 1rem 0'>", unsafe_allow_html=True)

# ── Chart logic ───────────────────────────────────────────────────────────────

if generate:
    if not uploaded_file:
        st.error("Please upload a CSV file first.")
    else:
        target_seconds = parse_timeframe(tf_input)
        if not target_seconds or target_seconds <= 0:
            st.error("Could not understand the timeframe. Try: `22.5` · `22:30` · `22 min 30 sec`")
        else:
            try:
                with st.spinner("Loading and aggregating..."):
                    df  = load_csv(uploaded_file)
                    agg = aggregate(df, target_seconds)

                if len(agg) == 0:
                    st.warning("Aggregation produced no candles. Check your CSV file.")
                else:
                    label = format_timeframe_label(target_seconds)

                    # Stats row
                    last       = agg.iloc[-1]
                    prev_close = agg.iloc[-2]["close"] if len(agg) > 1 else last["open"]
                    change     = last["close"] - prev_close
                    change_pct = (change / prev_close) * 100 if prev_close else 0
                    color_cls  = "green" if change >= 0 else "red"
                    arrow      = "▲" if change >= 0 else "▼"

                    st.markdown(f"""
                    <div class="stats-row">
                        <div class="stat-card">
                            <div class="stat-label">Open</div>
                            <div class="stat-value">{last['open']:.4f}</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">High</div>
                            <div class="stat-value green">{last['high']:.4f}</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Low</div>
                            <div class="stat-value red">{last['low']:.4f}</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Close</div>
                            <div class="stat-value">{last['close']:.4f}</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Change</div>
                            <div class="stat-value {color_cls}">{arrow} {change_pct:.2f}%</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Bars</div>
                            <div class="stat-value">{len(agg)}</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Timeframe</div>
                            <div class="stat-value">{label}</div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

                    # Chart
                    fig = build_chart(agg, label)
                    st.plotly_chart(fig, use_container_width=True, config={
                        "scrollZoom": True,
                        "displayModeBar": True,
                        "modeBarButtonsToRemove": [
                            "lasso2d", "select2d", "autoScale2d",
                            "zoomIn2d", "zoomOut2d", "zoom2d",
                            "resetScale2d"
                        ],
                        "modeBarButtonsToAdd": ["drawline", "eraseshape"],
                        "displaylogo": False,
                        "toImageButtonOptions": {
                            "format": "png",
                            "filename": f"candle_{label}",
                            "scale": 2
                        }
                    })

            except Exception as e:
                st.error(f"Error: {str(e)}")

else:
    # Empty state
    st.markdown("""
    <div style="
        height: 500px;
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        color: #2a2e39;
        font-family: 'JetBrains Mono', monospace;
        font-size: 14px;
        letter-spacing: 1px;
        border: 1px solid #1e222d;
        border-radius: 10px;
        background: #0f1217;
    ">
        <div style="font-size: 48px; margin-bottom: 16px; opacity: 0.3">📈</div>
        <div>UPLOAD A CSV AND PRESS GENERATE CHART</div>
        <div style="font-size: 10px; margin-top: 8px; color: #1e222d">
            TradingView export · 1s or 5s · any custom timeframe
        </div>
    </div>
    """, unsafe_allow_html=True)
