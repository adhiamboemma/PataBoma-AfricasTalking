from django.contrib import admin
from .models import House


@admin.register(House)
class HouseAdmin(admin.ModelAdmin):
    list_display = (
        'title',
        'house_type',
        'area',
        'rent_per_month',
        'landlord_name',
        'landlord_phone',
        'is_available',
        'date_listed',
    )
    list_filter = ('area', 'house_type', 'is_available')
    search_fields = ('title', 'landlord_name', 'landlord_phone', 'description')
    list_editable = ('is_available',)
    ordering = ('area', 'rent_per_month')
    fieldsets = (
        ('Property Details', {
            'fields': ('title', 'house_type', 'area', 'rent_per_month', 'description')
        }),
        ('Landlord Contact', {
            'fields': ('landlord_name', 'landlord_phone')
        }),
        ('Availability', {
            'fields': ('is_available',)
        }),
    )
