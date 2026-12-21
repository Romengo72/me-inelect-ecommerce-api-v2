# comptes/urls.py
from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

app_name = 'comptes'

urlpatterns = [
    # ────────────────────────────────────────
    # Vues HTML classiques
    # ────────────────────────────────────────
    path('inscription/', views.inscription, name='inscription'),
    path('profil/', views.profil, name='profil'),
    path('login/', auth_views.LoginView.as_view(template_name='comptes/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='produits:liste'), name='logout'),

    # ────────────────────────────────────────
    # Dashboard classique + paramètres du site
    # ────────────────────────────────────────
    path('admin-dashboard/', views.dashboard_stats, name='admin_dashboard'),
    path('site-settings/', views.get_site_settings, name='site_settings'),
    path('ad-zones/', views.get_ad_zones, name='ad_zones'),
    path('pole-news/', views.get_pole_news, name='pole_news'),
    path('track-visit/', views.track_visit, name='track_visit'),

    # ────────────────────────────────────────
    # Contact
    # ────────────────────────────────────────
    path('contact/', views.submit_contact_message, name='submit_contact'),
    path('contact/messages/', views.list_contact_messages, name='list_contact_messages'),
    path('contact/messages/<int:message_id>/read/', views.mark_message_read, name='mark_message_read'),

    # ────────────────────────────────────────
    # Recherche globale
    # ────────────────────────────────────────
    path('search/', views.search_all, name='search_all'),

    # ────────────────────────────────────────
    # Dashboard financier
    # ────────────────────────────────────────
    path('financial-dashboard/', views.financial_dashboard, name='financial_dashboard'),

    # ────────────────────────────────────────
    # Gestion des clients (non-employés)
    # ────────────────────────────────────────
    path('clients/', views.list_clients_by_category, name='list_clients_by_category'),
    path('clients/update-category/', views.update_client_category, name='update_client_category'),

    # ────────────────────────────────────────
    # Gestion des employés (créés par admin)
    # ────────────────────────────────────────
    path('employees/', views.list_employees, name='list_employees'),
    path('employees/create/', views.create_employee, name='create_employee'),
    path('employees/<int:user_id>/delete/', views.delete_employee, name='delete_employee'),

    # ────────────────────────────────────────
    # Permissions granulaires
    # ────────────────────────────────────────
    path('employees-permissions/', views.list_employees_permissions, name='list_employees_permissions'),
    path('update-employee-permissions/', views.update_employee_permissions, name='update_employee_permissions'),
    path('my-permissions/', views.get_my_permissions, name='get_my_permissions'),

    path('positions/', views.list_positions, name='list_positions'),
]