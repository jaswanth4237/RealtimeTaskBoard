#!/usr/bin/env python3
import asyncio
import argparse
import time
import json
import os
import urllib.request
import urllib.parse
import http.cookiejar
import websockets
import statistics

# Helper to load default credentials from submission.json
def load_default_credentials():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sub_path = os.path.join(base_dir, 'submission.json')
    if os.path.exists(sub_path):
        try:
            with open(sub_path, 'r') as f:
                data = json.load(f)
                creds = data.get('testCredentials', {}).get('user1', {})
                return creds.get('email', 'user1@example.com'), creds.get('password', 'password123')
        except Exception:
            pass
    return 'user1@example.com', 'password123'

def get_session_cookie(base_url, email, password):
    """Programs a session login request to Django and returns the Session Cookie string."""
    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    
    login_url = f"{base_url.rstrip('/')}/api/login/"
    payload = json.dumps({"username": email, "password": password}).encode('utf-8')
    
    req = urllib.request.Request(
        login_url,
        data=payload,
        headers={'Content-Type': 'application/json'}
    )
    
    try:
        print(f"Attempting to authenticate against {login_url}...")
        with opener.open(req) as resp:
            body = json.loads(resp.read().decode('utf-8'))
            print(f"Logged in successfully as {body.get('email') or email}")
            for cookie in cj:               
                if cookie.name == 'sessionid':
                    return f"sessionid={cookie.value}"
    except Exception as e:
        print(f"Authentication failed: {e}")
    return None

async def run_client(client_id, ws_url, cookie, is_sender, message_count, delay, latency_list, stats, run_action=None):
    """Represents a single WebSocket connected client worker."""
    headers = {"Cookie": cookie} if cookie else {}
    stats['attempted'] += 1
    
    try:
        async with websockets.connect(ws_url, extra_headers=headers) as ws:
            stats['connected'] += 1
            print(f"[Client {client_id}] Connected.")
            
            # Sub-task to listen for incoming broadcast messages
            async def listen():
                try:
                    async for message in ws:
                        data = json.loads(message)
                        
                        # Latency measurement for task move broadcast
                        if data.get('type') == 'task.moved' and 'sent_at' in data and data['sent_at']:
                            recv_time = time.time()
                            latency = (recv_time - data['sent_at']) * 1000 # in ms
                            latency_list.append(latency)
                        
                        # Log replies for blocking tests
                        if 'info' in data:
                            print(f"[Client {client_id}] Received message: {data['info']}")
                            
                except websockets.exceptions.ConnectionClosed:
                    pass
                except Exception as e:
                    print(f"[Client {client_id}] Error in listener: {e}")

            listener_task = asyncio.create_task(listen())

            # If this client is a sender, periodically broadcast actions
            if is_sender:
                if run_action in ['sleep_blocking', 'sleep_async']:
                    # Trigger the blocking or async sleep experiment
                    print(f"[Client {client_id}] Triggering {run_action} on server...")
                    await ws.send(json.dumps({
                        "action": run_action
                    }))
                    await asyncio.sleep(3) # Wait for execution
                else:
                    # Sender sends task move actions
                    for i in range(message_count):
                        await asyncio.sleep(delay)
                        payload = {
                            "action": "move_task",
                            "task_id": 1,
                            "new_status": "in_progress" if (i % 2 == 0) else "done",
                            "sent_at": time.time()
                        }
                        print(f"[Client {client_id}] Sending move_task #{i+1}...")
                        await ws.send(json.dumps(payload))
                    
                    # Small grace period after last send to receive replies
                    await asyncio.sleep(2)
            else:
                # Listener client stays connected during duration
                while not stats['finished']:
                    await asyncio.sleep(0.5)

            # Cancel listener loop cleanly
            listener_task.cancel()
            try:
                await listener_task
            except asyncio.CancelledError:
                pass
                
    except Exception as e:
        stats['failed'] += 1
        print(f"[Client {client_id}] Connection error: {e}")

async def main():
    parser = argparse.ArgumentParser(description="RealtimeTaskBoard WebSocket Benchmark & Load Test Tool")
    parser.add_argument("--clients", type=int, default=10, help="Number of concurrent WebSocket clients")
    parser.add_argument("--board-id", type=int, default=1, help="Board ID to connect to")
    parser.add_argument("--url", type=str, default="http://localhost:8000", help="Base HTTP URL of server")
    parser.add_argument("--ws-url", type=str, default=None, help="Force specific WebSocket URL (ws://...)")
    parser.add_argument("--email", type=str, default=None, help="Login email")
    parser.add_argument("--password", type=str, default=None, help="Login password")
    parser.add_argument("--messages", type=int, default=5, help="Number of messages to send per sender")
    parser.add_argument("--delay", type=float, default=1.0, help="Delay between messages in seconds")
    parser.add_argument("--blocking-test", action="store_true", help="Run the blocking time.sleep(2) demonstration")
    parser.add_argument("--async-test", action="store_true", help="Run the asyncio.sleep(2) demonstration")
    
    args = parser.parse_args()
    
    # 1. Fetch credentials
    email = args.email
    password = args.password
    if not email or not password:
        email, password = load_default_credentials()

    # 2. Authenticate to get Django session cookie
    cookie = get_session_cookie(args.url, email, password)
    if not cookie:
        print("Warning: Connecting without session cookies (expect close code 4001).")

    # 3. Determine WebSocket URL
    ws_url = args.ws_url
    if not ws_url:
        parsed = urllib.parse.urlparse(args.url)
        ws_scheme = "wss" if parsed.scheme == "https" else "ws"
        ws_url = f"{ws_scheme}://{parsed.netloc}/ws/board/{args.board_id}/"

    print(f"Connecting {args.clients} clients concurrently to {ws_url}...")

    latency_list = []
    stats = {
        'attempted': 0,
        'connected': 0,
        'failed': 0,
        'finished': False
    }

    # Decide action mode
    run_action = None
    if args.blocking_test:
        run_action = 'sleep_blocking'
    elif args.async_test:
        run_action = 'sleep_async'

    start_time = time.time()
    
    # Create client tasks
    client_tasks = []
    for client_id in range(1, args.clients + 1):
        # Let client 1 be the active sender / requester
        is_sender = (client_id == 1)
        client_tasks.append(
            run_client(
                client_id=client_id,
                ws_url=ws_url,
                cookie=cookie,
                is_sender=is_sender,
                message_count=args.messages,
                delay=args.delay,
                latency_list=latency_list,
                stats=stats,
                run_action=run_action
            )
        )

    # Run all clients concurrently
    await asyncio.gather(*client_tasks)
    stats['finished'] = True
    duration = time.time() - start_time

    # 4. Report performance metrics
    success_rate = (stats['connected'] / stats['attempted']) * 100 if stats['attempted'] > 0 else 0
    print("\n" + "="*50)
    print("BENCHMARK REPORT")
    print("="*50)
    print(f"Total Connections Attempted: {stats['attempted']}")
    print(f"Successfully Connected:      {stats['connected']}")
    print(f"Connection Success Rate:     {success_rate:.2f}%")
    print(f"Benchmark Duration:          {duration:.2f} seconds")
    
    if run_action:
        print(f"Demonstration run executed:  {run_action}")
        print("Note: Check console output of the server to observe loop freeze (blocking vs async).")
    else:
        print(f"Broadcast Messages Received: {len(latency_list)}")
        if latency_list:
            avg_lat = statistics.mean(latency_list)
            min_lat = min(latency_list)
            max_lat = max(latency_list)
            std_lat = statistics.stdev(latency_list) if len(latency_list) > 1 else 0.0
            print(f"Average Broadcast Latency:   {avg_lat:.2f} ms")
            print(f"Min Latency:                 {min_lat:.2f} ms")
            print(f"Max Latency:                 {max_lat:.2f} ms")
            print(f"Latency Standard Deviation:  {std_lat:.2f} ms")
        else:
            print("No latency metrics recorded (no broadcast messages received).")
    print("="*50)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nBenchmark cancelled by user.")
