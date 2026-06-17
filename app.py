"""
Streamlit dashboard for real-time monitoring.
"""
import streamlit as st
import httpx
import time
import pandas as pd
import plotly.express as px
from datetime import datetime
import os

# 1. Page config
st.set_page_config(
    page_title="IoT Telemetry Analyzer",
    page_icon="📡",
    layout="wide",
)

# 2. API base URL
API_URL = os.getenv("API_URL", "http://localhost:8000")

def fetch_data(endpoint: str, params: dict = None):
    try:
        with httpx.Client(base_url=API_URL, timeout=5.0) as client:
            response = client.get(endpoint, params=params)
            response.raise_for_status()
            return response.json()
    except Exception as e:
        st.error(f"Failed to fetch data from API: {e}")
        return None

def post_data(endpoint: str, json: dict = None):
    try:
        with httpx.Client(base_url=API_URL, timeout=5.0) as client:
            response = client.post(endpoint, json=json)
            response.raise_for_status()
            return response.json()
    except Exception as e:
        st.error(f"Failed to post data to API: {e}")
        return None

# Sidebar
with st.sidebar:
    st.header("Controls")
    if st.button("🔄 Refresh Data"):
        st.rerun()
    
    severity_filter = st.selectbox(
        "Severity Filter",
        ["all", "low", "medium", "high", "critical"]
    )
    device_filter = st.text_input("Device Filter (Optional)")

# Main Layout
st.title("📡 IoT Telemetry Dashboard")

stats = fetch_data("/alerts/stats")
if stats:
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Readings", stats["total_readings"])
    col2.metric("Total Anomalies", stats["total_anomalies"])
    col3.metric("Unacknowledged Alerts", stats["unacknowledged_count"])
    latest_time = stats["latest_reading_time"]
    col4.metric("Latest Reading Time", latest_time[:19] if latest_time else "N/A")
else:
    st.warning(f"API not running or unreachable at {API_URL}. Start with: uvicorn src.api.main:app")
    st.stop()

tab1, tab2, tab3 = st.tabs(["📊 Live Telemetry", "⚠️ Anomalies", "🔔 Active Alerts"])

with tab1:
    st.subheader("Live Telemetry")
    params = {"limit": 200}
    if device_filter:
        params["device_id"] = device_filter
    
    readings = fetch_data("/telemetry", params=params)
    if readings:
        df = pd.DataFrame(readings)
        # Convert timestamp strings to datetime objects
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        
        # We need to drop NA or handle plotting when multiple sensors
        fig = px.line(
            df,
            x="timestamp",
            y="value",
            color="device_id",
            facet_row="sensor_type",
            title="Telemetry Data by Sensor Type",
            markers=True
        )
        fig.update_yaxes(matches=None) # Allow independent y-axes per facet
        fig.update_layout(height=800)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No telemetry data available yet.")

with tab2:
    st.subheader("All Anomalies")
    params = {"limit": 50}
    if severity_filter != "all":
        params["severity"] = severity_filter

    anomalies = fetch_data("/anomalies", params=params)
    if anomalies and anomalies.get("count", 0) > 0:
        df_anomalies = pd.DataFrame(anomalies["anomalies"])
        
        # Display as a dataframe for quick viewing
        display_df = df_anomalies[["detected_at", "device_id", "sensor_type", "severity", "value", "acknowledged"]]
        
        def color_severity(val):
            colors = {
                "critical": "background-color: #ffcccc; color: #cc0000",
                "high": "background-color: #ffe6cc; color: #e65c00",
                "medium": "background-color: #ffffcc; color: #b3b300",
                "low": "background-color: #cceeff; color: #0077b3"
            }
            return colors.get(val, "")
            
        st.dataframe(display_df.style.map(color_severity, subset=["severity"]), use_container_width=True)
        
        st.subheader("Anomaly Details")
        for anomaly in anomalies["anomalies"]:
            with st.expander(f"{anomaly['detected_at']} | {anomaly['device_id']} | {anomaly['sensor_type']} | Severity: {anomaly['severity'].upper()}"):
                st.write(f"**Value:** {anomaly['value']} {anomaly['unit']}")
                st.write(f"**Z-Score:** {anomaly['threshold']['z_score']:.2f}")
                st.write(f"**Explanation:**")
                st.info(anomaly.get("llm_explanation") or "No explanation available.")
    else:
        st.info("No anomalies found matching criteria.")

with tab3:
    st.subheader("Active (Unacknowledged) Alerts")
    params = {"limit": 50}
    # To filter unacknowledged, we use the /alerts endpoint which already filters
    alerts_data = fetch_data("/alerts", params=params)
    
    if alerts_data and alerts_data.get("count", 0) > 0:
        for alert in alerts_data["anomalies"]:
            severity = alert["severity"]
            
            # Choose alert styling
            if severity == "critical":
                card = st.error
            elif severity == "high":
                card = st.warning
            else:
                card = st.info
                
            with st.container():
                card(f"**{severity.upper()} Alert**: {alert['device_id']} - {alert['sensor_type']} reading {alert['value']} {alert['unit']}")
                st.write(f"_{alert['detected_at']}_")
                st.write(alert.get("llm_explanation", "No explanation available."))
                
                # Acknowledge button
                if st.button("Acknowledge", key=f"ack_{alert['anomaly_id']}"):
                    response = post_data("/alerts/acknowledge", json={"anomaly_id": alert["anomaly_id"]})
                    if response and response.get("success"):
                        st.success("Alert acknowledged!")
                        time.sleep(1)
                        st.rerun()
                st.divider()
    else:
        st.success("No active alerts! 🎉")
