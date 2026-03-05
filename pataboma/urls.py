"""
PataBoma URL Configuration
"""
from django.contrib import admin
from django.urls import path
from listings import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('ussd/', views.ussd_callback, name='ussd_callback'),
]
