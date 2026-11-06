from django import forms
from django.contrib import admin
from django.core.exceptions import ValidationError
from simple_history.admin import SimpleHistoryAdmin

from .fields import huella_documento
from .models import Banco, Cargo, Concepto, Contrato, CuentaBancaria, Periodo, Persona


def formulario_solo_escritura(modelo, campo, etiqueta, widget):
    """ModelForm que oculta un campo cifrado: nunca lo muestra, solo permite reemplazarlo.

    El campo real se excluye del formulario y se agrega `numero_nuevo`: obligatorio al
    crear, opcional al editar (vacío = conservar el valor actual).
    """

    class Formulario(forms.ModelForm):
        numero_nuevo = forms.CharField(label=etiqueta, required=False, widget=widget)

        class Meta:
            model = modelo
            exclude = (campo,)

        def clean_numero_nuevo(self):
            valor = self.cleaned_data['numero_nuevo']
            if not valor and self.instance.pk is None:
                raise ValidationError('Este campo es obligatorio.')
            return valor

        def clean(self):
            datos = super().clean()
            # Antes de _post_clean, para que Persona.clean() vea el número nuevo
            if datos.get('numero_nuevo'):
                setattr(self.instance, campo, datos['numero_nuevo'])
            return datos

    return Formulario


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


class CuentaBancariaInline(admin.TabularInline):
    model = CuentaBancaria
    extra = 0
    fields = ('banco', 'tipo', 'numero_enmascarado', 'activa')
    readonly_fields = fields
    can_delete = False
    show_change_link = True

    def has_add_permission(self, request, obj=None):
        return False


class ContratoInline(admin.TabularInline):
    model = Contrato
    extra = 0
    fields = ('cargo', 'tipo_vinculacion', 'fecha_ingreso', 'fecha_retiro', 'observacion_retiro')
    show_change_link = True


@admin.register(Persona)
class PersonaAdmin(SimpleHistoryAdmin):
    form = formulario_solo_escritura(
        Persona,
        'numero_documento',
        'Número de documento',
        forms.TextInput(attrs={'autocomplete': 'off'}),
    )
    fields = ('tipo_documento', 'documento_enmascarado', 'numero_nuevo', 'nombre_completo')
    readonly_fields = ('documento_enmascarado',)
    list_display = ('nombre_completo', 'tipo_documento', 'documento_enmascarado')
    list_filter = ('tipo_documento',)
    search_fields = ('nombre_completo',)
    inlines = [CuentaBancariaInline, ContratoInline]

    @admin.display(description='Documento')
    def documento_enmascarado(self, obj):
        return obj.documento_enmascarado() if obj.pk else '-'

    def get_search_results(self, request, queryset, search_term):
        # Además del nombre, busca la cédula por su huella (el número está cifrado en la BD)
        resultados, usar_distinct = super().get_search_results(request, queryset, search_term)
        if search_term.strip():
            resultados |= queryset.filter(documento_hash=huella_documento(search_term))
        return resultados, usar_distinct


@admin.register(CuentaBancaria)
class CuentaBancariaAdmin(SimpleHistoryAdmin):
    form = formulario_solo_escritura(
        CuentaBancaria,
        'numero',
        'Número de cuenta',
        forms.PasswordInput(render_value=False, attrs={'autocomplete': 'new-password'}),
    )
    fields = ('persona', 'banco', 'tipo', 'numero_enmascarado', 'numero_nuevo', 'activa')
    readonly_fields = ('numero_enmascarado',)
    list_display = ('persona', 'banco', 'tipo', 'numero_enmascarado', 'activa')
    list_filter = ('banco', 'tipo', 'activa')
    list_select_related = ('persona', 'banco')
    search_fields = ('persona__nombre_completo',)

    @admin.display(description='Número')
    def numero_enmascarado(self, obj):
        return obj.numero_enmascarado() if obj.pk else '-'


@admin.register(Contrato)
class ContratoAdmin(SimpleHistoryAdmin):
    list_display = ('persona', 'cargo', 'tipo_vinculacion', 'fecha_ingreso', 'fecha_retiro')
    list_filter = ('tipo_vinculacion', 'cargo')
    list_select_related = ('persona', 'cargo')
    search_fields = ('persona__nombre_completo',)
    date_hierarchy = 'fecha_ingreso'


@admin.register(Concepto)
class ConceptoAdmin(admin.ModelAdmin):
    list_display = ('codigo', 'nombre', 'naturaleza')
    list_filter = ('naturaleza',)
    search_fields = ('codigo', 'nombre')

    def get_readonly_fields(self, request, obj=None):
        # El código lo referencia el código de cálculo: se fija al crear
        return ('codigo',) if obj else ()


@admin.register(Periodo)
class PeriodoAdmin(admin.ModelAdmin):
    list_display = ('__str__', 'anio', 'mes', 'tipo', 'estado')
    list_filter = ('estado', 'tipo', 'anio')
