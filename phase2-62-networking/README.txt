Dependencies

Python 3.8+

pandas (pip install pandas)

matplotlib (pip install matplotlib)

psutil (pip install psutil) – for CPU usage monitoring

How to Run
1. Run the Server
python server.py


Server listens for client snapshots on UDP port 5000 (adjustable in code).

Logs metrics to server_metrics.csv.

Supports 4 concurrent clients.

2. Run the Clients

Open 1–4 terminals (for 1–4 players):

python client.py 

python client.py 

...


Each client sends periodic state updates and receives snapshots from the server.

Logs metrics to client_metrics.csv.

3. Test Network Conditions (Clumsy / Netem)

Use Clumsy on Windows to simulate:

Packet loss (2%, 5%)

Delay (100ms)

Duplication

4. Generate Plots

After running clients and server, generate plots:

python plot.py


Plots saved:

client_latency.png – Client-side latency

client_position_error.png – Euclidean error between displayed vs authoritative positions

server_cpu.png – Server CPU usage over time

Note: Bandwidth plot is skipped (not logged yet)

Metrics Collected

snapshot_id / seq_num – Identifiers

server_timestamp_ms – When server sent snapshot

recv_time_ms – When client received snapshot

latency_ms – End-to-end latency

jitter_ms – Variation in inter-arrival times

perceived_position_error – Difference between server and client positions

cpu_percent – Server CPU usage

Design Decisions

Protocol Name: GridSync v1

Header Structure:
| Field | Size | Description |
|--------------------|------|------------|
| protocol_id | 4 B | ASCII identifier |
| version | 1 B | Protocol version |
| msg_type | 1 B | SNAPSHOT, EVENT, ACK |
| snapshot_id | 4 B | Unique snapshot ID |
| seq_num | 4 B | Sequence number |
| server_timestamp | 8 B | Epoch milliseconds |
| payload_len | 2 B | Size of payload |
| checksum (optional) | 4 B | CRC32 |

Reliability:

Discard outdated snapshots (snapshot_id < last seen)

Duplicate suppression based on sequence number

Optional redundancy in Phase 2 not implemented (future work)

Smoothing:

Linear interpolation applied at client to reduce jitter

Screenshots

Screenshots of CSV logs under Clumsy tests are saved in screenshots/ folder:

client_metrics_loss2.png

client_metrics_delay100.png

server_metrics_loss5.png

Notes

Code is cross-platform; tested on Windows 10 + Python 3.13.

Ensure CSV files are not open while running server/client (avoids PermissionError).

