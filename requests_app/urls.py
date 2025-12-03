from django.shortcuts import render
from django.urls import path
from .views import generate_report_pdf
from .views import (
    load_resources_template,
    load_resources_employee,
    request_form_view,
    ajax_create_template,
    change_request_view,
    block_request_view,
    homepage_view,
    request_card_view,
    search_requests_view,
    general_request_view,
    reports_view,
    ajax_generate_report,
)

urlpatterns = [
    path('request/', request_form_view, name='request_form'),
    path('request/success/', lambda request: render(request, 'requests_app/success.html'), name='request_success'),
    path('request/another_success/', lambda request: render(request, "requests_app/another_success.html"), name="another_success"),
    path('ajax/create-template/', ajax_create_template, name='ajax_create_template'),
    path('ajax/load-resources-template/', load_resources_template, name='load_resources_template'),
    path('ajax/load-resources-employee/', load_resources_employee, name='load_resources_employee'),
    path('request/change/', change_request_view, name='change_request_form'),
    path('request/block/', block_request_view, name='block_request_form'),
    path("", homepage_view, name="home"),
    path("request/card/<str:req_type>/<int:pk>/", request_card_view, name="request_card"),
    path("requests/search/", search_requests_view, name="search_requests"),
    path("request/general/", general_request_view, name="general_request_form"),
    path("reports/", reports_view, name="reports"),
    path("reports/generate/", ajax_generate_report, name="ajax_generate_report"),
    path("reports/pdf/", generate_report_pdf, name="report_pdf"),

]
