# Real-Time Collaborative Task Board 📋⚡

[![Python Version](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![Django Version](https://img.shields.io/badge/django-4.2-green.svg)](https://www.djangoproject.com/)
[![Docker](https://img.shields.io/badge/docker-enabled-blue.svg)](https://www.docker.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A production-grade, highly responsive, real-time collaborative task board built with **Django**, **Django Channels (ASGI)**, **PostgreSQL**, and **Redis**. Multiple users can log in, view the status of tasks, drag and drop tasks between columns, and receive instant updates as other users move tasks or join/leave the page.

---

## 🏗️ System Architecture

The application is fully containerized and uses an asynchronous architecture to maintain long-lived WebSocket connections concurrently.

```mermaid
graph TD
    Client1[Collaborator A] <-->|WebSockets| Daphne[Daphne ASGI Server]
    Client2[Collaborator B] <-->|WebSockets| Daphne
    Daphne <-->|Auth & DB Operations| Django[Django ORM]
    Django <-->|Persistence| PostgreSQL[(PostgreSQL DB)]
    Daphne <-->|Channel Layer| RedisChannels[Redis Channel Layer]
    Daphne <-->|Presence Hashing| RedisPresence[Redis Presence Cache]
```

### Key Technical Patterns
1. **Asynchronous Handlers**: WebSockets are handled by Daphne, executing asynchronous loops without blocking the server.
2. **Channel Layers**: State updates (like task moves) are broadcast to all subscribers on a board group via the Redis channel layer.
3. **Redis-Backed Presence Tracking**: Tracks active websocket connections using Redis hashes to maintain an accurate list of online users.
4. **Thread-Safe ORM Interactions**: Database writes are wrapped with `database_sync_to_async` to prevent blocking the async event loop during database writes.

---

## 🚀 Quick Start (Docker Compose)

The easiest way to stand up the system is using Docker Compose, which configures PostgreSQL, Redis, and ASGI web containers automatically.

### 1. Configure the Environment
Copy the example environment file:
```bash
cp .env.example .env
```

### 2. Start the Stack
Run the following command to build and launch all containers:
```bash
docker-compose up --build
```
This command automatically:
* Starts **PostgreSQL** and **Redis** containers.
* Runs database migrations inside the Django container.
* Seeds initial test credentials and dummy tasks.
* Launches **Daphne** on port `8000`.

### 3. Log In
Open your browser and navigate to `http://localhost:8000/`. You can log in using either of the default seeded accounts:

| Email | Password | Role |
| :--- | :--- | :--- |
| `user1@example.com` | `password123` | Board Owner (Admin) |
| `user2@example.com` | `password123` | Collaborator |

---

## 🛠️ Local Development Setup (Manual)

If you prefer to run the Django server locally without dockerizing the web container, follow these steps.

### Prerequisites
* **Python 3.10+**
* **Redis** (running locally on port `6379` or accessible via a custom URL)
* **PostgreSQL** (running locally on port `5432` or custom)

### Setup Steps
1. **Create and Activate a Virtual Environment:**
   ```bash
   python -m venv venv
   # On Windows:
   venv\Scripts\activate
   # On macOS/Linux:
   source venv/bin/activate
   ```

2. **Install Dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure Environment Variables:**
   Modify your `.env` file to refer to your local databases, for example:
   ```env
   DEBUG=True
   SECRET_KEY=local-dev-key
   DATABASE_URL=postgres://postgres:postgres@localhost:5432/taskboard
   REDIS_URL=redis://localhost:6379/1
   ```

4. **Run Migrations & Seed:**
   ```bash
   python manage.py migrate
   python manage.py seed_data
   ```

5. **Start Daphne ASGI Server:**
   ```bash
   daphne -b 127.0.0.1 -p 8000 taskboard.asgi:application
   ```

---

## 📡 REST API & WebSocket Protocol Reference

### REST API Endpoints

| Endpoint | Method | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `/api/login/` | `POST` | Authenticate username/email & password and acquire session cookie | No |
| `/api/boards/` | `GET`, `POST` | List all boards or create a new board | Yes |
| `/api/boards/<board_id>/tasks/` | `GET`, `POST` | List tasks on a board or create a new task | Yes |

### WebSocket Protocol

Connect to the channel using:
```
ws://<server-host>/ws/board/<board_id>/
```
*Note: Handshake will fail with code `4001` if session authentication cookies are not present.*

#### Subscribing/Presence Event (Receive)
Upon connecting or when another user connects, the server broadcasts:
```json
{
  "type": "presence",
  "payload": {
    "action": "join",
    "user": "user1@example.com",
    "online_users": ["user1@example.com", "user2@example.com"]
  }
}
```

#### Moving a Task (Send)
To move a task across the columns (`todo`, `in_progress`, `done`), send:
```json
{
  "action": "move_task",
  "task_id": 4,
  "new_status": "in_progress",
  "sent_at": 1721415274.123
}
```

#### Broadcoast Moved Task Event (Receive)
All connected users receive the broadcast:
```json
{
  "type": "task.moved",
  "task_id": 4,
  "new_status": "in_progress",
  "moved_by": "user1@example.com",
  "sent_at": 1721415274.123
}
```

---

## 📈 Load Testing & Performance Benchmarks

The project comes equipped with an advanced benchmarking client located in the `scripts/` directory to simulate concurrent WebSocket clients and measure message broadcast latency.

For detailed instructions and parameters, see the [Scripts README](scripts/README.md).
