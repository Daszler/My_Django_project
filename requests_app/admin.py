from django.contrib import admin
from .models import (Request, Department, Employee,
                     AccessResource, AccessTemplate,
                     AccessChangeRequest, AccessBlockRequest,
                     GeneralRequest,)


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('name',)


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'department')
    list_filter = ('department',)
    search_fields = ('full_name',)    # <-- добавили


@admin.register(AccessResource)
class AccessResourceAdmin(admin.ModelAdmin):
    list_display = ('name',)
    list_filter = ('departments',)  # если ManyToManyField
    search_fields = ('name',)        # <-- добавили


@admin.register(AccessTemplate)
class AccessTemplateAdmin(admin.ModelAdmin):
    list_display = ('name', 'department')
    list_filter = ('department',)
    search_fields = ('name', 'description')


@admin.register(Request)
class RequestAdmin(admin.ModelAdmin):
    list_display = ('employee_declarant', 'config_source', 'created_at', 'status','display_resources')

    def display_resources(self, obj):
        return ", ".join([r.name for r in obj.resources.all()])

    display_resources.short_description = "Ресурсы"
    list_filter = ('status', 'config_source', 'employee_declarant')
    search_fields = ('employee_name', 'reason')
    autocomplete_fields = ['employee_declarant', 'reference_employee', 'access_template', 'resources']
    readonly_fields = ('created_at',)
    filter_horizontal = ('resources',)


@admin.register(AccessChangeRequest)
class AccessChangeRequestAdmin(admin.ModelAdmin):
    list_display = (
        'employee_declarant',
        'target_employee',
        'created_at',
        'status',
    )
    list_filter = ('employee_declarant', 'target_employee')
    search_fields = ('reason',)
    readonly_fields = ('created_at',)
    filter_horizontal = ('resources',)


@admin.register(AccessBlockRequest)
class AccessBlockRequestAdmin(admin.ModelAdmin):
    list_display = (
        "employee_declarant",
        "target_employee",
        "created_at",
        "department",
        "status")

    date_hierarchy = "created_at"
    search_fields = ("employee_declarant__last_name",
                     "target_employee__last_name", "reason")


@admin.register(GeneralRequest)
class GeneralRequestAdmin(admin.ModelAdmin):
    list_display = (
        "employee_declarant",   # заявитель
        "department",           # подразделение
        "cabinet",              # кабинет заявителя
        "created_at",           # дата/время создания
        "status",               # статус (Новая, В работе, …)
    )

    list_filter = ("status",)
    date_hierarchy = "created_at"
    search_fields = (
        "employee_declarant__last_name",
        "employee_declarant__first_name",
        "cabinet",
        "description",
    )
    ordering = ("-created_at",)