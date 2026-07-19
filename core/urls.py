from django.urls import path
from . import views
from django.contrib.auth import views as auth_views

urlpatterns = [
    # Frontend Pages
    path('', views.index, name='index'),
    path('board/<int:board_id>/', views.board_detail, name='board_detail'),
    path('login/', views.CustomLoginView.as_view(), name='login'),
    path('logout/', views.CustomLogoutView.as_view(), name='logout'),

    # REST API endpoints
    path('api/login/', views.APILoginView.as_view(), name='api_login'),
    path('api/boards/', views.BoardListCreateView.as_view(), name='api_boards'),
    path('api/boards/<int:board_id>/tasks/', views.BoardTasksListCreateView.as_view(), name='api_board_tasks'),
]
