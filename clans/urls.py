from django.urls import path

from . import views

app_name = 'clans'

urlpatterns = [
    path('', views.index, name='index'),
    path('api/lookup/', views.api_lookup, name='api_lookup'),
    path('clan-images/<slug:slug>.jpg', views.clan_image, name='clan_image'),
]
