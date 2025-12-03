from django import forms
from .models import (
    AccessChangeRequest,
    AccessBlockRequest,
    AccessTemplate,
    AccessResource,
    Employee,
    ConnectionVariant,
    Department,
    Request,
    GeneralRequest,
)


class RequestForm(forms.ModelForm):
    resources = forms.ModelMultipleChoiceField(
        queryset=AccessResource.objects.none(),
        widget=forms.SelectMultiple(attrs={'class': 'form-select', 'size': '6'}),
        required=False,
        label="Ресурсы доступа"
    )

    department = forms.ModelChoiceField(
        queryset=Department.objects.all(),
        label="Подразделение",
        required=True,
        widget=forms.Select(attrs={'class': 'form-select'})
    )

    class Meta:
        model = Request
        fields = [
            'employee_declarant',
            'basis_document',
            'reason',
            'employee_name',
            'config_source',
            'access_template',
            'reference_employee',
            'resources',
        ]
        widgets = {
            'reason': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'config_source': forms.RadioSelect(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Добавление классов Bootstrap вручную
        self.fields['employee_declarant'].widget.attrs.update({'class': 'form-select'})
        self.fields['basis_document'].widget.attrs.update({'class': 'form-control'})
        self.fields['employee_name'].widget.attrs.update({'class': 'form-control'})
        self.fields['access_template'].widget.attrs.update({'class': 'form-select'})
        self.fields['reference_employee'].widget.attrs.update({'class': 'form-select'})
        self.fields['config_source'].widget.attrs.update({'class': 'form-check-input'})
        self.fields['config_source'].label = 'Источник конфигурации доступа'

        # Динамическая загрузка ресурсов
        if 'reference_employee' in self.data and self.data.get('config_source') == 'copy':
            try:
                reference_employee_id = int(self.data.get('reference_employee'))
                employee = Employee.objects.get(pk=reference_employee_id)
                self.fields['resources'].queryset = AccessResource.objects.filter(departments=employee.department)
            except (ValueError, Employee.DoesNotExist):
                pass
        elif 'access_template' in self.data and self.data.get('config_source') == 'template':
            try:
                template_id = int(self.data.get('access_template'))
                template = AccessTemplate.objects.get(pk=template_id)
                self.fields['resources'].queryset = template.resources.all()
            except (ValueError, AccessTemplate.DoesNotExist):
                pass
        elif self.instance.pk:
            if self.instance.config_source == 'copy' and self.instance.reference_employee:
                self.fields['resources'].queryset = AccessResource.objects.filter(
                    departments=self.instance.reference_employee.department
                )
            elif self.instance.config_source == 'template' and self.instance.access_template:
                self.fields['resources'].queryset = self.instance.access_template.resources.all()


class AccessChangeRequestForm(forms.ModelForm):
    class Meta:
        model = AccessChangeRequest
        fields = [
            'employee_declarant',
            'department',
            'basis_document',
            'reason',
            'target_employee',
            'resources'
        ]
        widgets = {
            'reason': forms.Textarea(attrs={'rows': 3}),
            'resources': forms.SelectMultiple(attrs={'size': 6}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Bootstrap классы
        for name, field in self.fields.items():
            if isinstance(field.widget, (forms.Select, forms.SelectMultiple)):
                field.widget.attrs.update({'class': 'form-select'})
            elif not isinstance(field.widget, forms.FileInput):
                field.widget.attrs.update({'class': 'form-control'})

        # Загружаем все ресурсы
        self.fields['resources'].queryset = AccessResource.objects.all()

        # Устанавливаем выбранные ресурсы для сотрудника
        if 'target_employee' in self.data:
            try:
                emp_id = int(self.data.get('target_employee'))
                employee = Employee.objects.get(pk=emp_id)
                self.fields['resources'].initial = AccessResource.objects.filter(departments=employee.department)
            except (ValueError, Employee.DoesNotExist):
                pass
        elif self.instance.pk and self.instance.target_employee:
            self.fields['resources'].initial = self.instance.resources.all()


class AccessBlockRequestForm(forms.ModelForm):
    class Meta:
        model = AccessBlockRequest
        fields = [
            "employee_declarant",
            "department",
            "basis_document",
            "reason",
            "target_employee",
        ]
        widgets = {
            "reason": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Bootstrap-классы
        for name, field in self.fields.items():
            if isinstance(field.widget, (forms.Select,)):
                field.widget.attrs.update({"class": "form-select"})
            elif not isinstance(field.widget, forms.FileInput):
                field.widget.attrs.update({"class": "form-control"})


class RequestCardForm(forms.ModelForm):
    """
    Универсальная «карточка»-форма.
    Модель подставляется динамически через modelform_factory во view.
    """

    # дополнительные галочки (их нет в модели – мы их «связываем» вручную)
    connection_local = forms.BooleanField(label="Локальное подключение",  required=False)
    connection_remote = forms.BooleanField(label="Удалённое подключение", required=False)

    # ──────────────────────────────
    #  Meta без model – её добавит modelform_factory()
    #  оставляем все поля модели (exclude = [])
    # ──────────────────────────────
    class Meta:
        exclude: list[str] = []
        widgets = {
            "reason": forms.Textarea(attrs={"rows": 3}),
        }

    # какие поля показываем только для чтения
    READONLY_FIELDS = {
        "employee_declarant",
        "department",
        "target_employee",
        "reason",
        "basis_document",
    }

    # ──────────────────────────────
    #  Инициализация: Bootstrap-классы,
    #  readonly/disabled и установка initial
    # ──────────────────────────────
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for name, field in self.fields.items():
            widget = field.widget

            # 1. Чек-боксы
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault("class", "form-check-input")
                continue

            # 2. Файл-инпуты
            if isinstance(widget, forms.FileInput):
                widget.attrs.setdefault("class", "form-control")
                if name in self.READONLY_FIELDS:
                    widget.attrs["disabled"] = True
                continue

            # 3. Select / остальные
            css = "form-select" if isinstance(widget, (forms.Select, forms.SelectMultiple)) \
                                 else "form-control"
            widget.attrs.setdefault("class", css)

            if name in self.READONLY_FIELDS:
                widget.attrs["readonly"] = True

            if "executor" in self.fields:
                qs = Employee.objects.filter(
                    department__name="Управление эксплуатации ИС"
                )
                # если отдел пока пуст, подстраховываемся и берём всех
                if not qs.exists():
                    qs = Employee.objects.all()

                self.fields["executor"].queryset = qs.order_by("full_name")

        # ── начальные галочки из connection_variants модели ──
        variants = set()
        if self.instance and getattr(self.instance, "connection_variants", ""):
            variants = set(self.instance.connection_variants.split(","))

        self.fields["connection_local"].initial = ConnectionVariant.LOCAL  in variants
        self.fields["connection_remote"].initial = ConnectionVariant.REMOTE in variants


class GeneralRequestForm(forms.ModelForm):
    class Meta:
        model = GeneralRequest
        fields = ["employee_declarant", "department", "cabinet", "description"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in self.fields.values():
            css = "form-select" if isinstance(f.widget, forms.Select) else "form-control"
            f.widget.attrs.setdefault("class", css)
