from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.views import LoginView, LogoutView
from django.contrib.auth import authenticate, login
from rest_framework import generics, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny
from .models import Board, Task
from .serializers import BoardSerializer, TaskSerializer

# --- REST API Views ---

class BoardListCreateView(generics.ListCreateAPIView):
    queryset = Board.objects.all()
    serializer_class = BoardSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

class BoardTasksListCreateView(generics.ListCreateAPIView):
    serializer_class = TaskSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        board_id = self.kwargs.get('board_id')
        return Task.objects.filter(board_id=board_id)

    def perform_create(self, serializer):
        board_id = self.kwargs.get('board_id')
        board = get_object_or_404(Board, id=board_id)
        serializer.save(board=board)

# --- Frontend Templates Views ---

@login_required
def index(request):
    """List all boards or redirect to a board if only one exists, or let users create a new board."""
    boards = Board.objects.all()
    return render(request, 'core/index.html', {'boards': boards})

@login_required
def board_detail(request, board_id):
    """View details of a board with task list columns and active WebSocket connection."""
    board = get_object_or_404(Board, id=board_id)
    tasks = board.tasks.all()
    users = User.objects.all()
    return render(request, 'core/board.html', {
        'board': board,
        'tasks': tasks,
        'users': users,
        'board_id': board_id
    })

class CustomLoginView(LoginView):
    template_name = 'core/login.html'

class CustomLogoutView(LogoutView):
    next_page = 'login'


class APILoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        username = request.data.get('username') or request.data.get('email')
        password = request.data.get('password')

        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return Response({'detail': 'Successfully logged in.', 'email': user.email}, status=200)
        return Response({'error': 'Invalid credentials.'}, status=400)
