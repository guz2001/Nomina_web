from django.contrib import admin

from .models import Banco, Cargo


@admin.register(Cargo)
class CargoAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'activo')
    list_filter = ('activo',)
    search_fields = ('nombre', 'nombre_normalizado')
    readonly_fields = ('nombre_normalizado',)


@admin.register(Banco)
class BancoAdmin(admin.ModelAdmin):
    list_display = ('nombre',)
    search_fields = ('nombre', 'nombre_normalizado')
    readonly_fields = ('nombre_normalizado',)
