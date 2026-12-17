from django.db import transaction
from .analysis import refresh_skills_from_rows, enqueue
from django.contrib import admin
from .models import (
    Researcher, Department, Project, Publication, 
    Skill, Tag, EntityTag, FundingAgency, 
    FundingAgencyGrant, Notification, CollaborationRequest,
    ProjectResearcher,
    ResearcherSkill  # <-- YENİ: Yetenek ilişkisi mühürlendi!
)

# ---------------------------------------------------------
# 0. INLINES: OTONOM ALT YÖNETİM PANELLERİ 🛰️
# ---------------------------------------------------------

class ProjectResearcherInline(admin.TabularInline):
    """Proje sayfasında mürettebat listesini yönetmek için."""
    model = ProjectResearcher
    extra = 1

class ResearcherSkillInline(admin.TabularInline):
    """
    YENİ: Araştırmacı sayfasında yetenekleri ve seviyelerini (0-100)
    doğrudan yönetebilmen için eklendi.
    """
    model = ResearcherSkill
    extra = 1

# ---------------------------------------------------------
# 1. ARAŞTIRMACI (RESEARCHER) - GÜNCELLEME 🚀
# ---------------------------------------------------------
@admin.register(Researcher)
class ResearcherAdmin(admin.ModelAdmin):
    list_display = ('researcher_id', 'full_name', 'role', 'department', 'email')
    list_display_links = ('full_name',)
    list_filter = ('role', 'department')
    search_fields = ('full_name', 'email')
    # Araştırmacı içinden yeteneklerini direkt yönet:
    inlines = [ResearcherSkillInline]
    readonly_fields = ('skills', 'embedding', 'embedding_model', 'suggestions_json', 'is_analyzing')

    def save_related(self, request, form, formsets, change):
        formsets = list(formsets)
        inline_changed = any(formset.has_changed() for formset in formsets)
        super().save_related(request, form, formsets, change)
        if inline_changed:
            refresh_skills_from_rows(form.instance.pk)
        elif any(key in form.changed_data for key in ('bio', 'title', 'department')) and len((form.instance.bio or '').strip()) >= 10:
            enqueue(form.instance)

# ---------------------------------------------------------
# 2. PROJELER (PROJECTS)
# ---------------------------------------------------------
# server/core/admin.py

@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    # 🛰️ MÜHÜR: 'status' alanları 'phase' olarak güncellendi
    list_display = ('project_id', 'title', 'phase', 'pi', 'created_at')
    list_filter = ('phase', 'department') 
    search_fields = ('title', 'summary')
    inlines = [ProjectResearcherInline]
    readonly_fields = ('embedding', 'embedding_model')

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if not change or any(key in form.changed_data for key in ('title','summary','requirements')):
            enqueue(obj)

# ---------------------------------------------------------
# 3. İŞBİRLİĞİ TALEPLERİ VE DİĞERLERİ
# ---------------------------------------------------------
@admin.register(CollaborationRequest)
class CollaborationRequestAdmin(admin.ModelAdmin):
    list_display = ('request_id', 'sender', 'receiver', 'project', 'status', 'created_at')
    list_filter = ('status', 'request_type')
    readonly_fields = tuple(field.name for field in CollaborationRequest._meta.fields)

    def has_add_permission(self, request):
        return False

@admin.register(ProjectResearcher)
class ProjectResearcherAdmin(admin.ModelAdmin):
    list_display = ('project', 'researcher', 'role', 'joined_at')
    list_filter = ('role', 'project')

@admin.register(ResearcherSkill)
class ResearcherSkillAdmin(admin.ModelAdmin):
    """Yetenek eşleşmelerini bağımsız yönetmek için."""
    list_display = ('researcher', 'skill', 'level')
    list_filter = ('skill', 'level')

    def save_model(self, request, obj, form, change):
        previous = ResearcherSkill.objects.filter(pk=obj.pk).values_list('researcher_id',flat=True).first() if change else None
        super().save_model(request, obj, form, change)
        for pk in {previous, obj.researcher_id} - {None}:
            refresh_skills_from_rows(pk)

    @transaction.atomic
    def delete_model(self, request, obj):
        pk = obj.researcher_id
        super().delete_model(request, obj)
        refresh_skills_from_rows(pk)

    @transaction.atomic
    def delete_queryset(self, request, queryset):
        ids = list(queryset.values_list('researcher_id',flat=True).distinct())
        super().delete_queryset(request, queryset)
        for pk in ids:
            refresh_skills_from_rows(pk)

@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('department_id', 'name')

# Basit Kayıtlar
@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if change and 'name' in form.changed_data:
            for pk in ResearcherSkill.objects.filter(skill=obj).values_list('researcher_id',flat=True).distinct():
                refresh_skills_from_rows(pk)

    @transaction.atomic
    def delete_model(self, request, obj):
        ids = list(ResearcherSkill.objects.filter(skill=obj).values_list('researcher_id',flat=True).distinct())
        super().delete_model(request, obj)
        for pk in ids:
            refresh_skills_from_rows(pk)

    @transaction.atomic
    def delete_queryset(self, request, queryset):
        ids = list(ResearcherSkill.objects.filter(skill__in=queryset).values_list('researcher_id',flat=True).distinct())
        super().delete_queryset(request, queryset)
        for pk in ids:
            refresh_skills_from_rows(pk)
admin.site.register(Tag)
admin.site.register(Publication)
admin.site.register(FundingAgency)
admin.site.register(FundingAgencyGrant)
admin.site.register(EntityTag)
admin.site.register(Notification)