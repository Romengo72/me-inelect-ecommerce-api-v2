# genealogy/urls.py
from django.urls import path, include
from rest_framework.routers import DefaultRouter

from . import views
from . import qcm_views

router = DefaultRouter()
router.register('members', views.FamilyMemberViewSet, basename='family-member')

urlpatterns = [
    path('access/', views.genealogy_access, name='genealogy-access'),
    path('tree/', views.genealogy_tree, name='genealogy-tree'),
    path('stats/', views.genealogy_stats, name='genealogy-stats'),

    # ⭐ AVANT le router
    path('members/merge/', views.merge_members, name='merge-members'),

    path('', include(router.urls)),

    path('families/', views.families_list_create, name='families-list-create'),
    path('families/accept-invite/', views.family_accept_invite, name='family-accept-invite'),
    path('families/<int:family_id>/', views.family_detail, name='family-detail'),
    path('families/<int:family_id>/users/', views.family_users_list, name='family-users-list'),
    path('families/<int:family_id>/users/<int:user_id>/remove/',
         views.family_remove_user, name='family-remove-user'),
    path('families/<int:family_id>/invite/', views.family_invite_user, name='family-invite-user'),
    path('families/<int:family_id>/tree/', views.family_tree, name='family-tree'),
    path('families/<int:family_id>/stats/', views.family_stats, name='family-stats'),
    path('families/<int:family_id>/search/', views.family_search, name='family-search'),
    path('families/<int:family_id>/relationship/',
         views.family_relationship, name='family-relationship'),

    path('qcm/current/', qcm_views.qcm_current, name='qcm-current'),
    path('qcm/save/', qcm_views.qcm_save, name='qcm-save'),
    path('qcm/submit/', qcm_views.qcm_submit, name='qcm-submit'),

    # ⭐ PHASE 5.3 — Recherche inter-familles + contact
    path('families/<int:family_id>/toggle-public/',
         views.toggle_family_public, name='toggle-family-public'),
    path('families/<int:family_id>/contact-request/',
         views.send_contact_request, name='send-contact-request'),
    path('search-identity/', views.search_identity_view, name='search-identity'),
    path('contact-requests/', views.my_contact_requests, name='my-contact-requests'),
    path('contact-requests/<int:request_id>/respond/',
         views.respond_contact_request, name='respond-contact-request'),
]