# comptes/urls.py
from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

app_name = 'comptes'

urlpatterns = [
    path('inscription/', views.inscription, name='inscription'),
    path('profil/', views.profil, name='profil'),
    path('login/', auth_views.LoginView.as_view(template_name='comptes/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='produits:liste'), name='logout'),
    path('admin-dashboard/', views.dashboard_stats, name='admin_dashboard'),

    # Paramètres du site
    path('site-settings/', views.get_site_settings, name='site_settings'),
    path('ad-zones/', views.get_ad_zones, name='ad_zones'),
    path('pole-news/', views.get_pole_news, name='pole_news'),
    path('track-visit/', views.track_visit, name='track_visit'),
    path('update-employee-permissions/', views.update_employee_permissions, name='update_employee_permissions'),

    # ⭐ NOUVEAU — Contact
    path('contact/', views.submit_contact_message, name='submit_contact'),
    path('contact/messages/', views.list_contact_messages, name='list_contact_messages'),
    path('contact/messages/<int:message_id>/read/', views.mark_message_read, name='mark_message_read'),

    # ⭐ NOUVEAU — Recherche
    path('search/', views.search_all, name='search_all'),
]