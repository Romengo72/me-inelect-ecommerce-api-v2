# genealogy/urls.py
from django.urls import path, include
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register('members', views.FamilyMemberViewSet, basename='family-member')

urlpatterns = [
    path('access/', views.genealogy_access, name='genealogy-access'),
    path('tree/', views.genealogy_tree, name='genealogy-tree'),
    path('stats/', views.genealogy_stats, name='genealogy-stats'),
    path('', include(router.urls)),
]