from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.utils import timezone
from django.contrib.auth.models import User
from django.contrib.postgres.search import SearchVectorField
from django.db.models.signals import post_save
from django.dispatch import receiver


class Department(models.Model):
    department_id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=50, unique=True, null=True, blank=True)
    faculty = models.CharField(max_length=150, null=True, blank=True)

    class Meta:
        db_table = 'department'

        unique_together = (('name', 'faculty'),)

    def __str__(self):
        return f"{self.code or ''} - {self.name}"


class Researcher(models.Model):
    # Temel Kimlik Bilgileri
    researcher_id = models.AutoField(primary_key=True)
    user = models.OneToOneField(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column='user_id'
    )
    full_name = models.CharField(max_length=150)
    email = models.CharField(max_length=150, unique=True)
    title = models.CharField(max_length=100, null=True, blank=True)
    is_analyzing = models.BooleanField(default=False)
    # Rol ve Departman
    role = models.CharField(max_length=20, default='student')
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        db_column='department_id',
        null=True,
        blank=True,
        related_name='researchers',
    )

    # İçerik ve AI Verileri
    bio = models.TextField(null=True, blank=True)
    skills = models.JSONField(default=dict, blank=True, null=True)

    # --- KRİTİK EKSİK: AI VECTOR EMBEDDING ---
    # Gemini'den gelen 768 veya 1536 boyutlu vektörleri burada saklayacağız.
    #
    embedding = models.JSONField(null=True, blank=True)
    embedding_model = models.CharField(max_length=100, blank=True, default='')
    # 🚀 YENİ MÜHÜR: Önerileri burada saklayarak GET hızını milisaniyelere düşüreceğiz.
    suggestions_json = models.JSONField(default=list, blank=True)
    # -----------------------------------------

    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'researcher'

    def __str__(self):
        return self.full_name


# core/models.py içindeki Project sınıfını güncelle:
class Project(models.Model):
    PHASE_CHOICES = [
    ('PLANNING', 'Planning'),
    ('ACTIVE', 'Active'),
    ('COMPLETED', 'Completed'),
    ]

    project_id = models.AutoField(primary_key=True)
    title = models.CharField(max_length=255)
    summary = models.TextField(null=True, blank=True)

    # 🚀 YENİ: Profesyonel Gereksinimler ve Bütçe
    requirements = models.TextField(null=True, blank=True)
    estimated_budget = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True)

    # 🔄 GÜNCELLEME: Status yerine dinamik Phase
    phase = models.CharField(max_length=20, choices=PHASE_CHOICES, default='PLANNING')

    # 🛰️ AI MÜHÜRÜ: Proje gereksinimlerinin vektör karşılığı
    embedding = models.JSONField(null=True, blank=True)
    embedding_model = models.CharField(max_length=100, blank=True, default='')

    # Diğer alanlar (pi, department, dates...) aynı kalıyor
    pi = models.ForeignKey('Researcher', on_delete=models.PROTECT, db_column='pi_id', related_name='projects_as_pi')
    department = models.ForeignKey('Department', on_delete=models.SET_NULL, db_column='department_id', null=True, blank=True, related_name='projects')
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    search_vector = SearchVectorField(null=True, blank=True)
    class Meta:
        db_table = 'project'


    def __str__(self):
        return self.title


class ProjectResearcher(models.Model):
    id = models.AutoField(primary_key=True)

    project = models.ForeignKey(
        "Project",
        on_delete=models.CASCADE,
        db_column="project_id",
        related_name='memberships' # <--- views.py ile uyumlu hale getirildi
    )
    researcher = models.ForeignKey(
        "Researcher",
        on_delete=models.CASCADE,
        db_column="researcher_id",
    )
    role = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        help_text="Projede üstlendiği rol (PI, co-author, researcher vs.)"
    )

    # Bu alanlar veritabanında var, modelde de kesin olmalı
    contribution_pct = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    joined_at = models.DateField(null=True, blank=True)

    class Meta:
        db_table = "project_researcher"
        unique_together = ("project", "researcher")
        # managed = False satırını SİLDİK! Artık Django patron.

    def __str__(self):
        return f"{self.project.title} - {self.researcher.full_name}"



class Publication(models.Model):
    publication_id = models.AutoField(primary_key=True)
    title = models.CharField(max_length=255)
    venue = models.CharField(max_length=200, null=True, blank=True)
    year = models.IntegerField(null=True, blank=True)
    doi = models.CharField(max_length=100, null=True, blank=True)

    # 🔹 EKLEMEN GEREKEN ALAN 1
    publication_type = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        help_text="journal / conference / thesis gibi tür bilgisi"
    )

    # 🔹 EKLEMEN GEREKEN ALAN 2
    main_author = models.ForeignKey(
        "Researcher",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="main_publications",
        help_text="Bu yayının ana yazarı"
    )

    project = models.ForeignKey(
        Project,
        models.SET_NULL,
        db_column='project_id',
        null=True,
        blank=True,
        related_name='publications',
    )

    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'publication'


    def __str__(self):
        return self.title


class AuthorPublication(models.Model):
    publication = models.ForeignKey(
        "Publication",
        on_delete=models.CASCADE,
        db_column="publication_id",
    )
    researcher = models.ForeignKey(
        "Researcher",
        on_delete=models.CASCADE,
        db_column="researcher_id",
    )
    author_order = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text="Yayındaki yazar sırası (1 = birinci yazar, 2 = ikinci vb.)"
    )

    class Meta:
        db_table = "author_publication"
        unique_together = ("publication", "researcher")



class FundingAgency(models.Model):
    funding_agency_id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=200, unique=True)
    country = models.CharField(max_length=100, null=True, blank=True)
    website = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        db_table = 'funding_agency'


    def __str__(self):
        return self.name


class FundingAgencyGrant(models.Model):
    grant_id = models.AutoField(primary_key=True)

    project = models.ForeignKey(
        Project,
        models.CASCADE,
        db_column='project_id',
        related_name='funding_grants',
    )

    funding_agency = models.ForeignKey(
        FundingAgency,
        models.PROTECT,
        db_column='funding_agency_id',
        related_name='grants',
    )

    program_name = models.CharField(max_length=200, null=True, blank=True)
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    currency = models.CharField(max_length=10, default='TRY')
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)

    class Meta:
        db_table = 'funding_agency_grant'

        unique_together = (('project', 'funding_agency', 'program_name'),)

    def __str__(self):
        return f"{self.project} - {self.funding_agency} - {self.program_name or ''}"


class Tag(models.Model):
    tag_id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        db_table = 'tag'


    def __str__(self):
        return self.name


class EntityTag(models.Model):
    entity_tag_id = models.AutoField(primary_key=True)
    entity_type = models.CharField(max_length=30)   # researcher / project / publication
    entity_id = models.IntegerField()
    tag = models.ForeignKey(
        Tag,
        models.CASCADE,
        db_column='tag_id',
        related_name='entity_links',
    )

    class Meta:
        db_table = 'entity_tag'

        unique_together = (('entity_type', 'entity_id', 'tag'),)

    def __str__(self):
        return f"{self.entity_type}({self.entity_id}) -> {self.tag.name}"


class Skill(models.Model):
    skill_id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        db_table = 'skill'


    def __str__(self):
        return self.name


class ResearcherSkill(models.Model):
    researcher = models.ForeignKey(
        "Researcher",
        on_delete=models.CASCADE,
        db_column="researcher_id",
        related_name="researcher_skills" # <--- BU SATIR EKLENDİ!
    )
    skill = models.ForeignKey(
        "Skill",
        on_delete=models.CASCADE,
        db_column="skill_id",
    )

    # Skill scores share the same 0–100 scale across API, admin and matching.
    level = models.PositiveSmallIntegerField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Skill proficiency score from 0 to 100"
    )

    class Meta:
        db_table = "researcher_skill"
        unique_together = ("researcher", "skill")



# core/models.py EN ALTI
class CollaborationRequest(models.Model):
    REQUEST_TYPES = (
        ('invite', 'Davet (Gel Projeme Katıl)'),
        ('join_request', 'Katılım İsteği (Projene Katılabilir miyim?)'),
    )
    STATUS_CHOICES = (
        ('pending', 'Beklemede'),
        ('accepted', 'Kabul Edildi'),
        ('rejected', 'Reddedildi'),
    )

    request_id = models.AutoField(primary_key=True)

    # İlişkiler
    sender = models.ForeignKey('Researcher', on_delete=models.CASCADE, related_name='sent_requests')
    receiver = models.ForeignKey('Researcher', on_delete=models.CASCADE, related_name='received_requests')
    project = models.ForeignKey('Project', on_delete=models.CASCADE, related_name='collaboration_requests')

    # Durum Bilgileri
    request_type = models.CharField(max_length=20, choices=REQUEST_TYPES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')

    # --- MESAJ ALANLARI ---
    message = models.TextField(null=True, blank=True, help_text="İsteği gönderen kişinin notu")

    # YENİ EKLENEN ALAN: Cevaplayan kişinin mesajı
    response_message = models.TextField(null=True, blank=True, help_text="İsteği kabul/red eden kişinin notu")
    # ----------------------

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'collaboration_request'
        unique_together = ('sender', 'receiver', 'project')

    def __str__(self):
        return f"{self.sender} -> {self.receiver} ({self.status})"


# ---------------------------------------------------------
# 🔔 BİLDİRİM VE İLETİŞİM SİSTEMİ (Mühürlenmiş Versiyon)
# ---------------------------------------------------------

class Notification(models.Model):
    notification_id = models.AutoField(primary_key=True)
    recipient = models.ForeignKey(Researcher, on_delete=models.CASCADE, related_name='notifications')

    # 🛰️ KRİTİK BAĞ: Bildirimin hangi iş birliği talebine ait olduğunu mühürler.
    # Bu alan sayesinde "farklı isim çıkması" sorunu otonom olarak çözülür.
    request_id = models.IntegerField(null=True, blank=True)

    event_kind = models.CharField(max_length=32, default='legacy')
    title = models.CharField(max_length=255)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'notification'
        constraints = [models.UniqueConstraint(fields=['recipient', 'request_id', 'event_kind'], name='notification_event_unique')]
        ordering = ['-created_at']

    def __str__(self):
        return f"To: {self.recipient.full_name} | {self.title}"


# ---------------------------------------------------------
# 🚀 OTONOM SİNYAL MERKEZİ
# ---------------------------------------------------------



class DirectMessage(models.Model):
    sender = models.ForeignKey(Researcher, on_delete=models.CASCADE, related_name='direct_messages_sent')
    recipient = models.ForeignKey(Researcher, on_delete=models.CASCADE, related_name='direct_messages_received')
    body = models.CharField(max_length=4000)
    client_id = models.UUIDField()
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'direct_message'
        ordering = ['-id']
        constraints = [
            models.UniqueConstraint(fields=['sender', 'client_id'], name='dm_sender_client_unique'),
            models.CheckConstraint(condition=~models.Q(sender=models.F('recipient')), name='dm_no_self_message'),
        ]
        indexes = [
            models.Index(fields=['sender', 'recipient', '-id'], name='dm_pair_idx'),
            models.Index(fields=['recipient', 'read_at'], name='dm_unread_idx'),
        ]


class AnalysisJob(models.Model):
    researcher = models.ForeignKey(Researcher, null=True, blank=True, on_delete=models.CASCADE)
    project = models.ForeignKey(Project, null=True, blank=True, on_delete=models.CASCADE)
    fingerprint = models.CharField(max_length=64)
    kind = models.CharField(max_length=16, default='profile')
    status = models.CharField(max_length=16, default='pending')
    error = models.CharField(max_length=250, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=['status', 'created_at'], name='analysis_pending_idx')]


class DemoDataset(models.Model):
    name = models.CharField(max_length=100, unique=True)
    records = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
