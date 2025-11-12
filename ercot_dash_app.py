import requests
import dash
from dash import dcc, html
from dash.dependencies import Input, Output
from datetime import datetime, timedelta
import plotly.graph_objs as go

# --- CONFIG ---
USERNAME = "nishantmilind.kulkarni@nidec-industrial.com"
PASSWORD = "Nidec@2025"
CLIENT_ID = "fec253ea-0d06-4272-a5e6-b478baeecd70"
AUTH_URL = "https://ercotb2c.b2clogin.com/ercotb2c.onmicrosoft.com/B2C_1_PUBAPI-ROPC-FLOW/oauth2/v2.0/token"
SUBSCRIPTION_KEY = "d1b32329dc534177b557a1b4cc0ca77a"
SETTLEMENT_POINT = "LZ_WEST"
BASE_URL = "https://api.ercot.com/api/public-reports/np6-788-cd/lmp_node_zone_hub"

# --- AUTH ---
def get_access_token():
    payload = {
        "grant_type": "password",
        "username": USERNAME,
        "password": PASSWORD,
        "scope": f"openid {CLIENT_ID} offline_access",
        "client_id": CLIENT_ID,
        "response_type": "id_token"
    }
    try:
        response = requests.post(AUTH_URL, data=payload, timeout=10)
        response.raise_for_status()
        return response.json().get("access_token")
    except Exception as e:
        print("Token error:", e)
        return None

# --- DATA FETCH ---
def fetch_lmp_data(access_token, hours=2):
    end = datetime.now()
    start = end - timedelta(hours=hours)

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Ocp-Apim-Subscription-Key": SUBSCRIPTION_KEY
    }

    params_base = {
        "SCEDTimestampFrom": start.isoformat(),
        "SCEDTimestampTo": end.isoformat(),
        "settlementPoint": SETTLEMENT_POINT,
        "size": 100
    }

    try:
        r = requests.get(BASE_URL, headers=headers, params={**params_base, "page": 1}, timeout=10)
        r.raise_for_status()
        result = r.json()
        total_pages = result["_meta"]["totalPages"]
        all_data = result.get("data", [])

        for page in range(2, total_pages + 1):
            res = requests.get(BASE_URL, headers=headers, params={**params_base, "page": page}, timeout=10)
            res.raise_for_status()
            all_data.extend(res.json().get("data", []))

        parsed = []
        for row in all_data:
            try:
                ts = datetime.fromisoformat(row[0])
                lmp = float(row[3])
                parsed.append((ts, lmp))
            except:
                continue
        return sorted(parsed)
    except Exception as e:
        print("Fetch error:", e)
        return []

# --- DASH APP ---
app = dash.Dash(__name__)
app.title = "ERCOT LMP Monitor"

app.layout = html.Div([
    html.H2(f"Live LMP vs Time – {SETTLEMENT_POINT}"),
    dcc.Graph(id='lmp-plot'),
    dcc.Interval(id='interval-component', interval=5*60*1000, n_intervals=0)  # every 5 minutes
])

@app.callback(Output('lmp-plot', 'figure'), Input('interval-component', 'n_intervals'))
def update_plot(n):
    token = get_access_token()
    if not token:
        return go.Figure()

    data = fetch_lmp_data(token)
    if not data:
        return go.Figure()

    ts_list, lmp_list = zip(*data)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=ts_list, y=lmp_list, mode='lines+markers', name=SETTLEMENT_POINT))
    fig.update_layout(
        xaxis_title="Time",
        yaxis_title="LMP ($/MWh)",
        hovermode="x unified",
        template="plotly_white",
        margin=dict(l=40, r=20, t=40, b=40)
    )
    return fig

# --- RUN ---
if __name__ == '__main__':
    app.run(debug=True)