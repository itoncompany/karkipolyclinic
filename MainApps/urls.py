from django.urls import path
from MainApps import views


app_name = 'MainApps'

urlpatterns = [
    path('',views.home,name='home'),
    path('doctor/doctor-list/', views.doctor_list, name='doctor_list'),

]
