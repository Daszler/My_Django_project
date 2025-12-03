from django.db import models


# 1. Подразделение
class Department(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name="Наименование подразделения")

    def __str__(self):
        return self.name


# 2. Сотрудник
class Employee(models.Model):
    full_name = models.CharField(max_length=255, verbose_name="ФИО")
    department = models.ForeignKey(Department, on_delete=models.CASCADE, verbose_name="Подразделение")

    def __str__(self):
        return self.full_name


# 3. Ресурс доступа
class AccessResource(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name="Название ресурса")
    departments = models.ManyToManyField('Department', verbose_name="Доступно для подразделений")

    def __str__(self):
        return self.name


class RequestStatus(models.TextChoices):
    NEW = "new", "Новая"
    IN_WORK = "in_work", "В работе"
    DONE = "done", "Завершена"


class ConnectionVariant(models.TextChoices):
    LOCAL = "local",  "Локальное подключение"
    REMOTE = "remote", "Удалённое подключение"


class AccessTemplate(models.Model):
    name = models.CharField(max_length=255, verbose_name="Название шаблона")
    description = models.TextField(verbose_name="Описание", blank=True, null=True)
    department = models.ForeignKey(Department, on_delete=models.CASCADE, verbose_name="Подразделение")
    note = models.TextField(verbose_name="Примечание", blank=True, null=True)
    resources = models.ManyToManyField(AccessResource, verbose_name="Ресурсы доступа")

    def __str__(self):
        return self.name


class AccessRequestBase(models.Model):
    employee_declarant = models.ForeignKey(
        "Employee", on_delete=models.CASCADE, verbose_name="Заявитель"
    )
    basis_document = models.FileField(
        upload_to="documents/", blank=True, null=True,
        verbose_name="Документ-основание"
    )
    reason = models.TextField(verbose_name="Основание/причина")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Создана")
    status = models.CharField(
        max_length=16, choices=RequestStatus.choices,
        default=RequestStatus.NEW, verbose_name="Статус"
    )

    # новые поля для карточки
    connection_variants = models.CharField(
        max_length=16, blank=True, verbose_name="Варианты подключения",
        help_text="Через запятую: local,remote и т.д."
    )
    executor = models.ForeignKey(
        "Employee", on_delete=models.PROTECT, null=True, blank=True,
        related_name="executed_%(class)ss", verbose_name="Исполнитель"
    )

    class Meta:
        abstract = True
        ordering = ["-created_at"]

    # чтобы в шаблоне работал {{ obj.get_status_display }}
    def get_status_display(self):
        return RequestStatus(self.status).label

    def __str__(self):
        return f"Заявка #{self.pk} от {self.employee_declarant.full_name}"


class Request(AccessRequestBase):
    CONFIG_CHOICES = (
        ('template', 'На основе шаблона'),
        ('copy', 'Как у сотрудника'),
    )

    employee_name = models.CharField(max_length=100, verbose_name="Сотрудник")
    config_source = models.CharField(
        max_length=20,
        choices=CONFIG_CHOICES,
        default='template',
        verbose_name="Источник конфигурации доступа"
    )
    access_template = models.ForeignKey(
        AccessTemplate,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Выбранный шаблон"
    )
    reference_employee = models.ForeignKey(
        'Employee',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reference_requests",
        verbose_name="Сотрудник-прототип"
    )
    resources = models.ManyToManyField(AccessResource, verbose_name="Ресурсы доступа")


class AccessChangeRequest(AccessRequestBase):
    department = models.ForeignKey(
        Department, on_delete=models.CASCADE, verbose_name="Подразделение"
    )
    target_employee = models.ForeignKey(
        "Employee", on_delete=models.CASCADE, related_name="change_requests",
        verbose_name="Сотрудник"
    )
    resources = models.ManyToManyField(AccessResource, verbose_name="Ресурсы")


class AccessBlockRequest(AccessRequestBase):
    department = models.ForeignKey(
        Department, on_delete=models.CASCADE, verbose_name="Подразделение"
    )
    target_employee = models.ForeignKey(
        "Employee", on_delete=models.CASCADE, related_name="block_requests_target",
        verbose_name="Сотрудник"
    )


class GeneralRequest(AccessRequestBase):
    department = models.ForeignKey(Department, on_delete=models.PROTECT)
    cabinet = models.CharField(max_length=20)
    description = models.TextField()

