"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.contrib import admin
from django.urls import include, path

from core.views import health
from mcpserver.server import mcp

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health", health, name="health"),
    path("mcp", mcp, name="mcp"),
    path("api/", include("core.urls")),
    path("api/", include("households.urls")),
    path("api/", include("accounts.urls")),
    path("api/", include("budgets.urls")),
    path("api/", include("transactions.urls")),
    path("api/", include("imports.urls")),
    path("api/", include("forecasting.urls")),
    path("api/", include("reports.urls")),
    path("api/", include("backup.urls")),
    path("api/", include("banksync.urls")),
    path("api/", include("mcpserver.urls")),
    path("api/", include("sso.urls")),
]
