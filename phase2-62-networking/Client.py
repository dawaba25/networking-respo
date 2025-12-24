import socket
import struct
import threading
import time
import csv
import math
import os

try:
    import psutil
except Exception:
    psutil = None

from tinkter import GameGUI  # your GUI module

# ----- CONFIG -----
SERVER_ADDR = ("127.0.0.1", 9000)
PROTOCOL_ID = b"GSP1"
VERSION = 1
HEADER_FMT = "!4sBBIIQH"
HEADER_SIZE = struct.calcsize(HEADER_FMT)
GRID_SIZE = 5
UPDATE_RATE = 20  # snapshots/sec
# ------------------

# socket setup
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("", 0))
sock.settimeout(1.0)

# client state
assigned_id = None
client_color = None
display_grid = [[0]*GRID_SIZE for _ in range(GRID_SIZE)]
authoritative_grid = [[0]*GRID_SIZE for _ in range(GRID_SIZE)]
buffered_grid = [[0]*GRID_SIZE for _ in range(GRID_SIZE)]
last_snapshot_id = -1
last_recv_time = None
recv_intervals = []
lock = threading.Lock()
metrics_file = None

# --- FUNCTIONS ---

def send_join():
    """Send JOIN to server and get assigned ID/color"""
    global assigned_id, client_color, metrics_file
    while assigned_id is None:
        try:
            sock.sendto(b"JOIN", SERVER_ADDR)
            data, _ = sock.recvfrom(1024)
            if data.startswith(b"ASSIGN:"):
                parts = data.decode().split(":")
                assigned_id = int(parts[1])
                client_color = parts[2]
                print(f"[CLIENT] Assigned id {assigned_id}, color {client_color}")
                # metrics file unique per client
                metrics_file = f"client_{assigned_id}_{int(time.time()*1000)}.csv"
                # write CSV header
                with open(metrics_file, "w", newline="") as f:
                    w = csv.writer(f)
                    w.writerow([
                        "client_id","snapshot_id","seq_num","server_timestamp_ms",
                        "recv_time_ms","latency_ms","jitter_ms","perceived_position_error",
                        "cpu_percent","bandwidth_per_client_kbps"
                    ])
        except Exception:
            time.sleep(0.5)

def send_acquire(r, c):
    """Send ACQUIRE request to server"""
    pid = assigned_id % 256
    client_ts = int(time.time()*1000)
    payload = struct.pack("!HHBQ", r, c, pid, client_ts)
    payload_len = len(payload)
    header = struct.pack(HEADER_FMT, PROTOCOL_ID, VERSION, 3, 0, 0, 0, payload_len)
    pkt = header + payload
    try:
        sock.sendto(pkt, SERVER_ADDR)
    except Exception as e:
        print("[CLIENT] send_acquire error:", e)

    with lock:
        buffered_grid[r][c] = pid
        gui.set_buffered_grid(buffered_grid)

def parse_snapshot_packet(data):
    if len(data) < HEADER_SIZE:
        return None
    hdr = data[:HEADER_SIZE]
    proto, ver, msg_type, s_id, s_seq, server_ts, payload_len = struct.unpack(HEADER_FMT, hdr)
    if proto != PROTOCOL_ID:
        return None
    payload = data[HEADER_SIZE:HEADER_SIZE+payload_len]
    changes = []
    for i in range(0, len(payload), 5):
        chunk = payload[i:i+5]
        if len(chunk) < 5:
            break
        r, c, pid = struct.unpack("!HHB", chunk)
        changes.append((r, c, pid))
    return msg_type, s_id, s_seq, server_ts, changes

def receive_loop():
    global last_snapshot_id, last_recv_time
    while True:
        try:
            data, _ = sock.recvfrom(4096)
        except socket.timeout:
            continue
        except Exception:
            continue

        # --- GAME OVER handling ---
        try:
            text = data.decode()
            if text.startswith("GAMEOVER"):
                winner = int(text.split(":")[1])
                print(f"*** GAME OVER! Winner is Player {winner} ***")
                gui.after(0, gui.show_game_over, f"WINNER: Player {winner}")

                continue  
        except Exception:
            pass

        # --- process snapshots normally ---
        parsed = parse_snapshot_packet(data)
        if parsed is None:
            continue

        msg_type, s_id, s_seq, server_ts, changes = parsed
        if s_id <= last_snapshot_id:
            continue
        last_snapshot_id = s_id

      

        recv_time = int(time.time()*1000)
        latency = recv_time - server_ts
        jitter = 0
        if last_recv_time is not None:
            inter = recv_time - last_recv_time
            jitter = abs(inter - (1000/UPDATE_RATE))
            recv_intervals.append(inter)
        last_recv_time = recv_time

        with lock:
            if msg_type == 1:  
                for r in range(GRID_SIZE):
                    for c in range(GRID_SIZE):
                        authoritative_grid[r][c] = 0
                for r, c, pid in changes:
                    if 0 <= r < GRID_SIZE and 0 <= c < GRID_SIZE:
                        authoritative_grid[r][c] = pid
            else:  
                for r, c, pid in changes:
                    if 0 <= r < GRID_SIZE and 0 <= c < GRID_SIZE:
                        authoritative_grid[r][c] = pid

            # compute perceived error
            mismatches = 0
            for r in range(GRID_SIZE):
                for c in range(GRID_SIZE):
                    if authoritative_grid[r][c] != buffered_grid[r][c]:
                        mismatches += 1
            perceived_error = math.sqrt(mismatches)
            # update GUI
            for r in range(GRID_SIZE):
                for c in range(GRID_SIZE):
                    buffered_grid[r][c] = authoritative_grid[r][c]
            gui.set_buffered_grid(buffered_grid)

        # log metrics
        try:
            cpu = psutil.cpu_percent(interval=None) if psutil else 0.0
        except Exception:
            cpu = 0.0
        try:
            with open(metrics_file, "a", newline="") as f:
                w = csv.writer(f)
                w.writerow([assigned_id, s_id, s_seq, server_ts, recv_time, latency, jitter, perceived_error, cpu, 0.0])
        except Exception:
            pass

# --- MAIN ---

# temporary GUI until server assigns ID
gui = GameGUI(0, GRID_SIZE)

t_recv = threading.Thread(target=receive_loop, daemon=True)
t_recv.start()
send_join()

# replace GUI with assigned id
gui = GameGUI(assigned_id, GRID_SIZE)
gui.set_acquire_callback(send_acquire)
gui.set_buffered_grid(buffered_grid)
gui.run()

sock.close()
print("[CLIENT] Exiting")
