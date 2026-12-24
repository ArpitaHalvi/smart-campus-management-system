from django.urls import path
from . import views

urlpatterns = [
    path('', views.FacultyListCreateView.as_view(), name='faculty-list'),
    path('next-id/', views.NextFacultyIdView.as_view(), name='faculty-next-id'),
    path('<int:pk>/', views.FacultyDetailView.as_view(), name='faculty-detail'),
    path('<int:pk>/workload/', views.FacultyWorkloadView.as_view(), name='faculty-workload'),
]
