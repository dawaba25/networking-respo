#!/bin/bash

# Configuration
INTERFACE="lo" # Use 'lo' for localhost or your eth name
SERVER_IP="127.0.0.1"
DURATION=30    # Seconds to run each test
SCENARIOS=("baseline" "loss_2" "loss_5" "jitter_100")

# Function to clean up network settings
cleanup() {
    sudo tc qdisc del dev $INTERFACE root 2>/dev/null
    echo "Network settings cleared."
}

# Function to apply impairments
apply_impairment() {
    case $1 in
        "baseline") echo "Running Baseline (No impairment)";;
        "loss_2")   sudo tc qdisc add dev $INTERFACE root netem loss 2% ;;
        "loss_5")   sudo tc qdisc add dev $INTERFACE root netem loss 5% ;;
        "jitter_100") sudo tc qdisc add dev $INTERFACE root netem delay 100ms 10ms ;;
    esac
}

trap cleanup EXIT

for SCENARIO in "${SCENARIOS[@]}"; do
    echo "Starting Scenario: $SCENARIO"
    cleanup
    apply_impairment $SCENARIO
    
    # Start PCAP capture in background
    tcpdump -i $INTERFACE udp port 9000 -w "${SCENARIO}.pcap" &
    TCPDUMP_PID=$!
    
    # Start Server
    python3 server.py &
    SERVER_PID=$!
    sleep 2
    
    # Start 4 Clients
    for i in {1..4}; do
        python3 client.py &
    done
    
    sleep $DURATION
    
    # Kill processes
    kill $SERVER_PID
    kill $TCPDUMP_PID
    pkill -f client.py
    echo "Scenario $SCENARIO completed. Data saved."
done