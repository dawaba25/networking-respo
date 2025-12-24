import pandas as pd
import matplotlib.pyplot as plt
import os
#hot pathes el csv el 3ayz t3mlha plot
server_csv = "CUsersDELLDesktopteam62_phase1server_metrics.csv"
client_csv = "client_1_1766602554461.csv"

def plot_metric(df, x_col, y_col, title, filename):
    plt.figure(figsize=(8,5))
    plt.plot(df[x_col], df[y_col], marker='o', linestyle='-', markersize=3)
    plt.xlabel(x_col)
    plt.ylabel(y_col)
    plt.title(title)
    plt.grid(True)
    plt.savefig(filename)
    plt.close()
    print(f"Saved plot: {filename}")

# Load CSVs
if os.path.exists(client_csv):
    df_client = pd.read_csv(client_csv)
else:
    print(f"Client CSV not found: {client_csv}")
    df_client = None

if os.path.exists(server_csv):
    df_server = pd.read_csv(server_csv)
else:
    print(f"Server CSV not found: {server_csv}")
    df_server = None

# Example plots
if df_client is not None:
    df_client['latency_ms'] = df_client['recv_time_ms'] - df_client['server_timestamp_ms']
    plot_metric(df_client, 'seq_num', 'latency_ms', 'Client Latency per Packet', 'client_latency.png')
    plot_metric(df_client, 'seq_num', 'perceived_position_error', 'Client Position Error', 'client_position_error.png')

if df_server is not None:
    plot_metric(df_server, 'seq_num', 'cpu_percent', 'Server CPU Usage', 'server_cpu.png')
   
