from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from core.models import Board, Task

class Command(BaseCommand):
    help = 'Seeds initial data for RealtimeTaskBoard application'

    def handle(self, *args, **kwargs):
        self.stdout.write("Seeding data...")

        # 1. Create or get test users
        u1_email = "user1@example.com"
        u2_email = "user2@example.com"
        pword = "password123"

        u1, created_u1 = User.objects.get_or_create(username=u1_email, defaults={
            'email': u1_email,
            'is_staff': True,
            'is_superuser': True
        })
        if created_u1 or not u1.check_password(pword):
            u1.set_password(pword)
            u1.save()
            self.stdout.write(f"Created/updated user: {u1_email}")

        u2, created_u2 = User.objects.get_or_create(username=u2_email, defaults={
            'email': u2_email,
            'is_staff': False,
            'is_superuser': False
        })
        if created_u2 or not u2.check_password(pword):
            u2.set_password(pword)
            u2.save()
            self.stdout.write(f"Created/updated user: {u2_email}")

        # 2. Reseed boards and tasks (ensure clean/idempotent seed)
        # Clear existing boards to avoid duplicates during seeding
        Board.objects.all().delete()

        # Create 1 board
        board = Board.objects.create(
            name="Main Collaborative Board",
            owner=u1
        )
        self.stdout.write(f"Created board: {board.name}")

        # Create 3 tasks with different initial statuses
        tasks_data = [
            {"title": "Set up Postgres & Redis containers", "status": "todo", "assigned_to": u1},
            {"title": "Develop Django Channels consumer", "status": "in_progress", "assigned_to": u2},
            {"title": "Implement standard REST API endpoints", "status": "done", "assigned_to": u1},
        ]

        for t_data in tasks_data:
            task = Task.objects.create(
                title=t_data["title"],
                status=t_data["status"],
                board=board,
                assigned_to=t_data["assigned_to"]
            )
            self.stdout.write(f"Created task: {task.title} ({task.status})")

        self.stdout.write(self.style.SUCCESS("Database seeding completed running successfully!"))
