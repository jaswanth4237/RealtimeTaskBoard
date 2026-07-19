import json
import os
import redis as sync_redis
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from asgiref.sync import sync_to_async
from .models import Task

# -------------------------------------------------------------------------
# Redis presence helpers
# We lazy-initialize a Redis client to avoid module-level import failures.
# -------------------------------------------------------------------------

_redis_client = None

def _get_redis():
    global _redis_client
    if _redis_client is None:
        redis_url = os.environ.get('REDIS_URL', 'redis://redis:6379/1')
        _redis_client = sync_redis.from_url(redis_url, decode_responses=True)
    return _redis_client


def _add_presence(board_id, channel_name, email):
    key = f"board:{board_id}:presence"
    _get_redis().hset(key, channel_name, email)


def _remove_presence(board_id, channel_name):
    key = f"board:{board_id}:presence"
    _get_redis().hdel(key, channel_name)


def _get_online_users(board_id):
    key = f"board:{board_id}:presence"
    emails = _get_redis().hvals(key)
    return sorted(list(set(emails)))


add_presence = sync_to_async(_add_presence, thread_sensitive=False)
remove_presence = sync_to_async(_remove_presence, thread_sensitive=False)
get_online_users = sync_to_async(_get_online_users, thread_sensitive=False)


class BoardConsumer(AsyncWebsocketConsumer):

    async def connect(self):
        self.board_id = self.scope['url_route']['kwargs']['board_id']
        self.board_group_name = f'board_{self.board_id}'
        self.user = self.scope.get('user')

        # Reject unauthenticated connections with custom code 4001
        if not self.user or not self.user.is_authenticated:
            await self.close(code=4001)
            return

        # Join the board's channel-layer group
        await self.channel_layer.group_add(
            self.board_group_name,
            self.channel_name
        )
        await self.accept()

        # Track presence in Redis
        await add_presence(self.board_id, self.channel_name,
                           self.user.email or self.user.username)
        online_users = await get_online_users(self.board_id)

        # Broadcast join event to all clients in the group
        await self.channel_layer.group_send(
            self.board_group_name,
            {
                'type': 'presence.update',
                'action': 'join',
                'user': self.user.email or self.user.username,
                'online_users': online_users,
            }
        )

    async def disconnect(self, close_code):
        if hasattr(self, 'board_group_name'):
            await self.channel_layer.group_discard(
                self.board_group_name,
                self.channel_name
            )

            # Remove presence and broadcast leave event
            await remove_presence(self.board_id, self.channel_name)
            online_users = await get_online_users(self.board_id)

            await self.channel_layer.group_send(
                self.board_group_name,
                {
                    'type': 'presence.update',
                    'action': 'leave',
                    'user': self.user.email or self.user.username,
                    'online_users': online_users,
                }
            )

    async def receive(self, text_data):
        try:
            data = json.loads(text_data)
        except json.JSONDecodeError:
            return

        action = data.get('action')

        # ── Blocking experiment ──────────────────────────────────────────
        if action == 'sleep_blocking':
            import time
            time.sleep(2)   # deliberately blocks the event loop
            await self.send(text_data=json.dumps({'info': 'blocking sleep completed'}))
            return

        # ── Async experiment ─────────────────────────────────────────────
        elif action == 'sleep_async':
            import asyncio
            await asyncio.sleep(2)   # non-blocking
            await self.send(text_data=json.dumps({'info': 'async sleep completed'}))
            return

        # ── Move task ────────────────────────────────────────────────────
        if action == 'move_task':
            task_id = data.get('task_id')
            new_status = data.get('new_status')
            sent_at = data.get('sent_at')

            if task_id is not None and new_status is not None:
                # Safe async DB write via database_sync_to_async
                await self.update_task_status(task_id, new_status)

                # Broadcast to all consumers in the group
                await self.channel_layer.group_send(
                    self.board_group_name,
                    {
                        'type': 'task.moved',
                        'task_id': task_id,
                        'new_status': new_status,
                        'moved_by': self.user.email or self.user.username,
                        'sent_at': sent_at,
                    }
                )

    @database_sync_to_async
    def update_task_status(self, task_id, new_status):
        """Synchronous ORM call, safely wrapped for async context."""
        try:
            task = Task.objects.get(id=task_id, board_id=self.board_id)
            task.status = new_status
            task.save()
            return task
        except Task.DoesNotExist:
            return None

    # ── Channel-layer event handlers ─────────────────────────────────────

    async def task_moved(self, event):
        """Forwards a task.moved broadcast to this consumer's WebSocket."""
        await self.send(text_data=json.dumps({
            'type': 'task.moved',
            'task_id': event['task_id'],
            'new_status': event['new_status'],
            'moved_by': event['moved_by'],
            'sent_at': event.get('sent_at'),
        }))

    async def presence_update(self, event):
        """Forwards a presence broadcast to this consumer's WebSocket."""
        await self.send(text_data=json.dumps({
            'type': 'presence',
            'payload': {
                'action': event['action'],
                'user': event['user'],
                'online_users': event['online_users'],
            }
        }))
