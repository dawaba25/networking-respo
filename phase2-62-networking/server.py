import socket
import struct
import threading
import time
import csv
import psutil
from collections import deque

# ----- CONFIG -----
SERVER_ADDR = ("0.0.0.0", 9000)
GRID_SIZE = 5
UPDATE_RATE = 20  
PROTOCOL_ID = b"GSP1"
VERSION = 1
HEADER_FMT = "!4sBBIIQH"  # protocol_id, version, msg_type, snapshot_id, seq_num, server_ts(ms), payload_len
HEADER_SIZE = struct.calcsize(HEADER_FMT)
MAX_CLIENTS = 6
COLORS = ["red", "blue", "green", "orange", "purple", "cyan"]
FULL_EVERY = 50  # send full snapshot every N updates
RECENT_DELTAS_KEEP = 200
server_metrics_csv = r"C:\Users\DELL\Desktop\team62_phase1\server_metrics.csv"
# ------------------

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(SERVER_ADDR)
sock.setblocking(False)

grid = [[0 for _ in range(GRID_SIZE)] for _ in range(GRID_SIZE)]
clients = {}  
recent_deltas = deque(maxlen=RECENT_DELTAS_KEEP)
lock = threading.Lock()
snapshot_id = 0
seq_num = 0
full_counter = 0

#csv
with open(server_metrics_csv, "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["time_s", "snapshot_id", "seq_num", "cpu_percent", "note_or_kbps"])

def pick_color():
    used = {info['color'] for info in clients.values()}
    for c in COLORS:
        if c not in used:
            return c
    return COLORS[len(clients) % len(COLORS)]

def assign_client(addr):
    with lock:
        if addr in clients:
            return clients[addr]
        if len(clients) >= MAX_CLIENTS:
            return None
        new_id = max([info['id'] for info in clients.values()], default=0) + 1
        color = pick_color()
        clients[addr] = {'id': new_id, 'color': color, 'bytes_sent': 0, 'last_bw_ts': time.time()}
        print(f"[SERVER] Assigned {addr} -> id={new_id}, color={color}")
        return clients[addr]

def build_full_payload():
    parts = []
    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            parts.append(struct.pack("!HHB", r, c, grid[r][c]))
    return b"".join(parts)

def build_delta_payload(changes):
    return b"".join([struct.pack("!HHB", r, c, pid) for r, c, pid in changes])

def send_packet_to_addr(packet, addr):
    try:
        sock.sendto(packet, addr)
        with lock:
            if addr in clients:
                clients[addr]['bytes_sent'] += len(packet)
    except Exception as e:
        print(f"[SERVER] send error to {addr}: {e}")

def broadcast_snapshots_loop():
    global snapshot_id, seq_num, full_counter
    interval = 1.0 / UPDATE_RATE
    while True:
        t0 = time.time()
        game_over_sent = False

        with lock:
            snapshot_id += 1
            seq_num += 1

            # --- delta changes ---
            changes = []
            for r in range(GRID_SIZE):
                for c in range(GRID_SIZE):
                    pid = grid[r][c]
                    if pid != 0:
                        changes.append((r, c, pid))
            recent_deltas.append((snapshot_id, changes))

            # full vs delta
            if full_counter % FULL_EVERY == 0:
                payload = build_full_payload()
                msg_type = 1
            else:
                payload = build_delta_payload(changes)
                msg_type = 2

            payload_len = len(payload)
            header = struct.pack(
                HEADER_FMT, PROTOCOL_ID, VERSION, msg_type,
                snapshot_id, seq_num, int(time.time()*1000), payload_len
            )
            packet = header + payload
            dests = list(clients.keys())

            # --- GAME OVER check ---
            filled_cells = sum(1 for r in range(GRID_SIZE) for c in range(GRID_SIZE) if grid[r][c] != 0)
            if filled_cells == GRID_SIZE * GRID_SIZE:
                # pick winner (player with most cells)
                scores = {}
                for r in range(GRID_SIZE):
                    for c in range(GRID_SIZE):
                        pid = grid[r][c]
                        if pid != 0:
                            scores[pid] = scores.get(pid, 0) + 1
                winner = max(scores, key=scores.get)
                print(f"[SERVER] GAME OVER! Winner={winner}")
                # broadcast GAMEOVER to all clients
                for addr in dests:
                    try:
                        sock.sendto(f"GAMEOVER:{winner}".encode(), addr)
                    except:
                        pass
                game_over_sent = True

        # send snapshot normally
        for addr in dests:
            send_packet_to_addr(packet, addr)

        # CPU logging
        try:
            cpu = psutil.cpu_percent(interval=None)
        except Exception:
            cpu = 0.0
        with open(server_metrics_csv, "a", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([time.time(), snapshot_id, seq_num, cpu, ""])

        full_counter += 1
        elapsed = time.time() - t0
        if elapsed < interval:
            time.sleep(interval - elapsed)

        if game_over_sent:
            print("[SERVER] stopping broadcast after GAME OVER")
            break

def handle_incoming_loop():
    while True:
        try:
            data, addr = sock.recvfrom(4096)
        except BlockingIOError:
            time.sleep(0.001)
            continue
        except Exception as e:
            print(f"[SERVER] recv error: {e}")
            time.sleep(0.01)
            continue

        if data == b"JOIN":
            info = assign_client(addr)
            if info is None:
                try:
                    sock.sendto(b"BUSY", addr)
                except:
                    pass
                continue
            try:
                sock.sendto(f"ASSIGN:{info['id']}:{info['color']}".encode(), addr)
            except Exception:
                pass
            # send full snapshot immediately
            payload = build_full_payload()
            payload_len = len(payload)
            header = struct.pack(
                HEADER_FMT, PROTOCOL_ID, VERSION, 1, snapshot_id, seq_num, int(time.time()*1000), payload_len
            )
            send_packet_to_addr(header + payload, addr)
            continue

        if len(data) >= HEADER_SIZE:
            try:
                hdr = data[:HEADER_SIZE]
                proto, ver, msg_type, s_id, s_seq, srv_ts, payload_len = struct.unpack(HEADER_FMT, hdr)
            except Exception:
                continue
            if proto != PROTOCOL_ID:
                continue
            if msg_type == 3:
                payload = data[HEADER_SIZE:HEADER_SIZE+payload_len]
                try:
                    if len(payload) >= struct.calcsize("!HHBQ"):
                        r, c, pid, client_ts = struct.unpack("!HHBQ", payload[:struct.calcsize("!HHBQ")])
                    else:
                        continue
                except Exception:
                    continue
                with lock:
                    if 0 <= r < GRID_SIZE and 0 <= c < GRID_SIZE:
                        if grid[r][c] == 0:
                            grid[r][c] = pid

def bandwidth_monitor_loop():
    while True:
        time.sleep(1.0)
        with lock:
            for addr, info in list(clients.items()):
                now = time.time()
                interval = now - info.get('last_bw_ts', now)
                if interval <= 0:
                    interval = 1.0
                kbps = (info.get('bytes_sent', 0) * 8) / 1000.0 / interval
                info['bytes_sent'] = 0
                info['last_bw_ts'] = now
                with open(server_metrics_csv, "a", newline="") as f:
                    writer = csv.writer(f)
                    writer.writerow([time.time(), f"bw_client={info['id']}", "", "", kbps])

if __name__ == "__main__":
    print("[SERVER] listening on", SERVER_ADDR)
    threading.Thread(target=broadcast_snapshots_loop, daemon=True).start()
    threading.Thread(target=handle_incoming_loop, daemon=True).start()
    threading.Thread(target=bandwidth_monitor_loop, daemon=True).start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("[SERVER] shutting down")
        sock.close()
