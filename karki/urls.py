from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('allauth.urls')),
    path('', include('MainApps.urls')),
    path('admins/', include('Admins.urls')),
    path('accounting/', include('Accounting.urls')),
    path('doctors/', include('Doctors.urls')),
    path('patients/', include('Patients.urls')),
    path('pharmacy/', include('Pharmacy.urls')),
    path('blogs/', include('Blogs.urls')),
    path('auth/', include('Authentications.urls')),
    path('laboratory/', include('Laboratory.urls')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT) \
  + static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
