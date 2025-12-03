from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse, Http404
from django.views.decorators.csrf import csrf_exempt
import json
from django.forms import modelform_factory
from itertools import chain
from operator import itemgetter
from django.db.models import Value, CharField, F
from django.utils.timezone import localtime
from django.views.decorators.http import require_POST, require_GET
import datetime as dt
from django.template.loader import render_to_string
from weasyprint import HTML
from django.http import HttpResponse

from .forms import (
    AccessChangeRequestForm,
    AccessBlockRequestForm,
    RequestCardForm,
    RequestForm,
    GeneralRequestForm,
)
from .models import (
    Request,
    AccessResource,
    AccessChangeRequest,
    AccessBlockRequest,
    Employee,
    RequestStatus,
    ConnectionVariant,
    Department,
    AccessTemplate,
    GeneralRequest,
)

ALLOWED_ORDER = {"id", "declarant", "created_at", "status"}
STATUS_MAP = dict(RequestStatus.choices)


def request_form_view(request):
    if request.method == 'POST':
        form = RequestForm(request.POST, request.FILES)
        if form.is_valid():
            instance = form.save(commit=False)
            instance.save()
            form.save_m2m()
            return redirect('request_success')
    else:
        form = RequestForm()

    context = {
        'form': form,
        'departments': Department.objects.all(),
        'resources': list(
            AccessResource.objects.values("id", "name").order_by("name")
        ),

    }
    return render(request, 'requests_app/request_form.html', context)


@csrf_exempt
def ajax_create_template(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            name = data.get('name')
            description = data.get('description')
            department_id = data.get('department_id')
            resource_ids = data.get('resource_ids', [])

            if not name or not department_id:
                return JsonResponse({'success': False, 'error': 'Название и подразделение обязательны'})

            department = Department.objects.get(id=department_id)
            template = AccessTemplate.objects.create(
                name=name,
                description=description or '',
                department=department
            )
            resources = AccessResource.objects.filter(id__in=resource_ids)
            template.resources.set(resources)

            return JsonResponse({'success': True, 'id': template.id, 'name': template.name})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Неверный метод запроса'})


def load_resources_template(request):
    template_id = request.GET.get('template_id')
    try:
        template = AccessTemplate.objects.get(id=template_id)
        resources = template.resources.all()
        data = [{'id': r.id, 'name': r.name} for r in resources]
        return JsonResponse(data, safe=False)
    except AccessTemplate.DoesNotExist:
        return JsonResponse([], safe=False)


def load_resources_employee(request):
    employee_id = request.GET.get('reference_employee_id')
    try:
        emp_id = int(employee_id)
        employee = Employee.objects.get(id=employee_id)
        department = employee.department
        resources = AccessResource.objects.filter(departments=department)
        data = [{'id': r.id, 'name': r.name} for r in resources]
        return JsonResponse(data, safe=False)
    except Employee.DoesNotExist:
        return JsonResponse([], safe=False)


def change_request_view(request):
    if request.method == 'POST':
        form = AccessChangeRequestForm(request.POST, request.FILES)
        if form.is_valid():
            instance = form.save(commit=False)
            instance.save()
            form.save_m2m()
            return redirect('request_success')
    else:
        form = AccessChangeRequestForm()

    context = {
        'form': form,
        'departments': Department.objects.all(),
        'resources': list(
            AccessResource.objects.values('id', 'name').order_by('name')
        ),
    }
    return render(request, 'requests_app/change_request_form.html', context)


def block_request_view(request):
    if request.method == "POST":
        form = AccessBlockRequestForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            return redirect("request_success")      # сделайте такую страницу/URL
    else:
        form = AccessBlockRequestForm()

    # Отдаём все ресурсы, чтобы показать их в селекте «уже назначено»
    context = {
        "form": form,
        "resources": list(AccessResource.objects.values("id", "name").order_by("name")),
    }
    return render(request, "requests_app/block_request_form.html", context)


def request_card_view(request, req_type: str, pk: int):
    """Карточка заявки (grant / change / block)."""

    # ───── 1. Определяем модель + читаемое имя ─────
    if req_type == "grant":
        Model, kind_label = Request, "Предоставление доступа"
    elif req_type == "change":
        Model, kind_label = AccessChangeRequest, "Изменение доступа"
    elif req_type == "block":
        Model, kind_label = AccessBlockRequest, "Блокировка доступа"
    elif req_type == "general":
        Model, kind_label = GeneralRequest, "Общая заявка"
    else:
        raise Http404("Неизвестный тип заявки")

    instance = get_object_or_404(Model, pk=pk)

    # ─── 2. Формируем список exclude для каждой разновидности ───
    base_exclude = ["status"]  # во всех карточках поле hidden
    if req_type == "grant":
        exclude_fields = base_exclude + ["config_source", "resources", "department"]
    elif req_type == "change":
        exclude_fields = base_exclude + ["config_source", "resources"]
    elif req_type == "block":
        exclude_fields = base_exclude + ["resources"]  # у Block нет config_source
    else:  # general
        exclude_fields = base_exclude + [
            "department", "target_employee", "resources",
            "connection_variants", "config_source", "reason", "cabinet",
        ]

    DynamicCardForm = modelform_factory(
        Model,
        form=RequestCardForm,
        exclude=exclude_fields,
    )

    # ─── 3. Обработка POST / GET ────────────────────────────────
    if request.method == "POST":
        form = DynamicCardForm(request.POST, request.FILES, instance=instance)
        if form.is_valid():
            obj = form.save(commit=False)

            # варианты подключения – только если эти поля есть в форме
            if "connection_local" in form.cleaned_data:
                variants = []
                if form.cleaned_data.get("connection_local"):
                    variants.append(ConnectionVariant.LOCAL)
                if form.cleaned_data.get("connection_remote"):
                    variants.append(ConnectionVariant.REMOTE)
                obj.connection_variants = ",".join(variants)

            obj.status = RequestStatus.IN_WORK
            obj.save()
            form.save_m2m()
            return redirect("another_success")
    else:
        form = DynamicCardForm(instance=instance)

    return render(
        request,
        "requests_app/request_card.html",
        {
            "form": form,
            "request_obj": instance,
            "request_kind": kind_label,
        },
    )


def homepage_view(request):
    return render(request, "requests_app/home.html")


def search_requests_view(request):
    q = request.GET.get("q", "").strip()
    order = request.GET.get("order", "id")
    reverse = request.GET.get("dir", "desc") == "desc"

    # ① Cобираем три запроса, сводим к общему набору полей
    base = ("id", "declarant", "created_at", "status", "request_type")
    grant = (
        Request.objects
        .annotate(
            declarant=F("employee_declarant__full_name"),
            request_type=Value("grant", output_field=CharField()),
        )
        .values(*base)
    )

    change = (
        AccessChangeRequest.objects
        .annotate(
            declarant=F("employee_declarant__full_name"),
            request_type=Value("change", output_field=CharField()),
        )
        .values(*base)
    )

    block = (
        AccessBlockRequest.objects
        .annotate(
            declarant=F("employee_declarant__full_name"),
            request_type=Value("block", output_field=CharField()),
        )
        .values(*base)
    )

    general = (
        GeneralRequest.objects
        .annotate(
            declarant=F("employee_declarant__full_name"),
            request_type=Value("general", output_field=CharField()),
        )
        .values(*base)
    )
    objects = list(chain(grant, change, block, general))

    # ② Фильтр по поисковой строке
    if q:
        q_low = q.lower()
        objects = [
            o for o in objects
            if q_low in str(o["id"]).lower()
               or q_low in o["status"].lower()
               or q_low in o["request_type"]
        ]

    # ③ Сортировка
    if order not in ALLOWED_ORDER:
        order = "id"
    objects.sort(key=itemgetter(order), reverse=reverse)

    # ④ Приведём дату к локальному времени и формату для вывода
    for o in objects:
        o["created_at"] = localtime(o["created_at"])
        o["status_display"] = STATUS_MAP.get(o["status"], o["status"])

    ctx = {
        "objects": objects,
        "q": q,
        "order": order,
        "dir": "desc" if reverse else "asc",
        "header_cols": [
            ("id", "№"),
            ("declarant", "Заявитель"),  # ← новый столбец
            ("created_at", "Дата"),
            ("status", "Статус"),
        ],
    }
    return render(request, "requests_app/search_requests.html", ctx)


def general_request_view(request):
    if request.method == "POST":
        form = GeneralRequestForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("request_success")     # = /request/success/
    else:
        form = GeneralRequestForm()

    ctx = {"form": form}
    return render(request, "requests_app/general_request_form.html", ctx)


def make_rows(report_date: dt.date) -> list[dict]:
    """Агрегирует ВСЕ заявки за указанную дату (по типу и заявителю)."""
    base = dict(created_at__date=report_date)

    def _qs(model, label):
        return (
            model.objects
            .filter(**base)
            .annotate(
                declarant=F("employee_declarant__full_name"),
                rtype=Value(label, output_field=CharField()),
            )
            .values("declarant", "rtype", "status")  # status берём как есть
        )

    raw = list(chain(
        _qs(Request, "Предоставление"),
        _qs(AccessChangeRequest, "Изменение"),
        _qs(AccessBlockRequest, "Блокировка"),
        _qs(GeneralRequest, "Общая заявка"),
    ))

    agg: dict[tuple[str,str,str], int] = {}
    for row in raw:
        key = (row["declarant"], row["rtype"], row["status"])
        agg[key] = agg.get(key, 0) + 1

    return [
        {
            "num": i + 1,
            "declarant": k[0],
            "rtype":     k[1],
            "status":    STATUS_MAP.get(k[2], k[2]),   # русское имя
            "cnt":       cnt,
        }
        for i, (k, cnt) in enumerate(agg.items())
    ]


# ────────────────────────────────────────────────────────────────
# 1. СТРАНИЦА «ОТЧЁТЫ»
# ────────────────────────────────────────────────────────────────
@require_GET
def reports_view(request):
    """Выводит страницу с поиском и кнопкой «Добавить»."""
    employees = Employee.objects.values("id", "full_name").order_by("full_name")
    return render(request, "requests_app/reports.html", {"employees": employees})


# ────────────────────────────────────────────────────────────────
# 2. AJAX: ТАБЛИЧНЫЙ ОТЧЁТ
# ────────────────────────────────────────────────────────────────
@require_POST
def ajax_generate_report(request):
    emp_id = request.POST.get("employee_id")   # оставляем
    date_str = request.POST.get("report_date")

    try:
        report_date = dt.datetime.strptime(date_str, "%Y-%m-%d").date()
        employee = Employee.objects.get(pk=int(emp_id))
    except (ValueError, Employee.DoesNotExist):
        return JsonResponse({"success": False, "error": "Неверные данные"}, status=400)

    rows = make_rows(report_date)
    return JsonResponse({
        "success": True,
        "rows": rows,
        "employee": employee.full_name,
        "date": report_date.strftime("%d.%m.%Y"),
    })


# ────────────────────────────────────────────────────────────────
# 3. PDF-ОТЧЁТ
# ────────────────────────────────────────────────────────────────
@require_POST
def generate_report_pdf(request):
    emp_id   = request.POST.get("employee_id")
    date_str = request.POST.get("report_date")

    try:
        employee    = Employee.objects.get(pk=int(emp_id))
        report_date = dt.datetime.strptime(date_str, "%Y-%m-%d").date()
    except (ValueError, Employee.DoesNotExist):
        return HttpResponse("Неверные данные", status=400)

    rows = make_rows(report_date)

    html = render_to_string(
        "requests_app/report_pdf.html",
        {"rows": rows, "employee": employee, "report_date": report_date},
        request=request,
    )
    pdf = HTML(string=html, base_url=request.build_absolute_uri()).write_pdf()

    resp = HttpResponse(pdf, content_type="application/pdf")
    resp["Content-Disposition"] = (
        f'attachment; filename="report_{report_date}.pdf"'
    )
    return resp

