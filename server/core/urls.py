# server/core/urls.py

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .messaging import DirectMessageViewSet
from .realtime import RealtimeStatusView

# 1. JWT Token View'larını Çağırıyoruz (Giriş işlemleri için ŞART)
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)

# 2. Kendi View'larımızı Çağırıyoruz
# 🛡️ MÜHÜR: 'django import views' satırını sildik ve buraya NotificationViewSet'i ekledik
from .views import (
    RegisterView,
    NetworkViewSet,
    DashboardViewSet,
    DepartmentViewSet,
    ResearcherViewSet,
    ProjectViewSet,
    PublicationViewSet,
    FundingAgencyViewSet,
    FundingAgencyGrantViewSet,
    TagViewSet,
    EntityTagViewSet,
    SkillViewSet,
    NotificationViewSet, # 🚀 Buraya eklendi
)

# 3. Router Ayarları
router = DefaultRouter()
router.register(r'departments', DepartmentViewSet, basename='department')
router.register(r'researchers', ResearcherViewSet, basename='researcher')
router.register(r'projects', ProjectViewSet, basename='project')
router.register(r'publications', PublicationViewSet, basename='publication')
router.register(r'funding-agencies', FundingAgencyViewSet, basename='funding-agency')
router.register(r'funding-grants', FundingAgencyGrantViewSet, basename='funding-grant')
router.register(r'tags', TagViewSet, basename='tag')
router.register(r'entity-tags', EntityTagViewSet, basename='entity-tag')
router.register(r'skills', SkillViewSet, basename='skill')

# 🛰️ BİLDİRİM HATTI: Artık hata vermeden otonom olarak çalışacak
router.register(r'notifications', NotificationViewSet, basename='notifications')
router.register(r'messages', DirectMessageViewSet, basename='messages')

router.register(r'network', NetworkViewSet, basename='network')
router.register(r'dashboard', DashboardViewSet, basename='dashboard')

# 4. URL Yolları
urlpatterns = [
    path('realtime/', RealtimeStatusView.as_view(), name='realtime-status'),
    # --- AUTH (KİMLİK DOĞRULAMA) ---
    path('register/', RegisterView.as_view(), name='register'),

    # Giriş Yap (Token Al)
    path('token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),

    # --- ROUTER (DİĞER API UÇLARI) ---
    path('', include(router.urls)),
]
