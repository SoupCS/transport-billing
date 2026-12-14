from django.urls import path

from rentals import customer, views

app_name = "rentals"

urlpatterns = [
    path("", customer.catalog, name="catalog"),
    path("ride/<int:vehicle_id>/start/", customer.start, name="customer_start"),
    path("ride/<int:rental_id>/finish/", customer.finish, name="customer_finish"),
    path("ride/<int:rental_id>/progress/", customer.progress, name="customer_progress"),
    path("operator/", views.dashboard, name="dashboard"),
    path("transport/add/", views.add_vehicle, name="vehicle_add"),
    path("transport/<int:vehicle_id>/start/", views.start, name="start"),
    path("trips/<int:rental_id>/finish/", views.finish, name="finish"),
    path("trips/demo/", views.run_demo, name="demo"),
    path("trips/export.csv", views.export_csv, name="export"),
    path("tariffs/calculate/", views.calculate_quote, name="quote"),
]
