# 📊 Benchmarking & Load Testing Tool

This directory contains a Python command-line utility (`benchmark.py`) designed to load-test the real-time websocket server, evaluate network latency, and demonstrate the differences between thread-blocking and non-blocking asynchronous architectures.

---

## 🛠️ Usage Prerequisites

Ensure you have the required testing dependencies installed (built into Python standard library or standard packages in `requirements.txt`).

If executing outside Docker, make sure your virtual environment is active:
```bash
pip install websockets
```

---

## 🚀 Running Latency Benchmarks

To run a baseline test with **20 concurrent client connections** sending messages to the server:

```bash
python scripts/benchmark.py --clients 20 --messages 10 --delay 0.5
```

### Parameter Reference

| Argument | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `--clients` | `int` | `10` | Number of concurrent WebSocket clients to spawn. |
| `--board-id` | `int` | `1` | The target Board ID to join. |
| `--url` | `str` | `http://localhost:8000` | The backend server HTTP address used to fetch cookies. |
| `--ws-url` | `str` | `None` | Custom WebSocket URL to bypass auto-discovery. |
| `--email` | `str` | `None` | Django user login email (loads details from `submission.json` if empty). |
| `--password` | `str` | `None` | Django user login password. |
| `--messages` | `int` | `5` | Total messages sent by the active sender client (client #1). |
| `--delay` | `float` | `1.0` | Samping delay (seconds) between sequential messages. |
| `--blocking-test`| `flag` | `false` | Trigger a server-side `time.sleep(2)` event loop freeze demo. |
| `--async-test` | `flag` | `false` | Trigger a server-side `asyncio.sleep(2)` non-blocking demo. |

---

## 🧪 Event Loop Blocking Demonstrations

Django Channels handles WebSockets inside a single-threaded asynchronous context. If synchronous blocking commands (e.g. standard file I/O or `time.sleep`) are executed in an async consumer, they block the entire event loop, freezing all other clients' active requests.

You can observe this behavior directly using the benchmark tool:

### 1. The Blocking Test (Event Loop Freeze ⚠️)
Run the benchmark with the blocking sleep flag:
```bash
python scripts/benchmark.py --blocking-test --clients 5
```
* **What happens**: The sender client commands the server to execute a synchronous `time.sleep(2)`. The Daphne message dispatcher thread freezes. Other active connected clients experience latency spikes or socket timeouts because the event loop cannot service their sockets.

### 2. The Asynchronous Test (Smooth Concurrent execution ✅)
Run the benchmark with the async sleep flag:
```bash
python scripts/benchmark.py --async-test --clients 5
```
* **What happens**: The sender client commands the server to execute an `asyncio.sleep(2)`. While the sleeping task waits, the event loop yields control, servicing all other concurrent websocket events instantly.
