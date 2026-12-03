from django.db import models


class Clan(models.Model):
    """Represents one of the four student clans."""

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=100, unique=True)
    tagline = models.CharField(max_length=200, blank=True)
    accent_color = models.CharField(max_length=20, default='#6366f1')
    whatsapp_link = models.URLField(max_length=300, blank=True)

    class Meta:
        ordering = ['id']

    def __str__(self) -> str:
        return self.name


class Student(models.Model):
    """Represents an imported student assigned to a clan."""

    student_name = models.CharField(max_length=200)
    enrollment_no = models.CharField(max_length=64, null=True, blank=True)
    enrollment_no_key = models.CharField(
        max_length=64,
        unique=True,
        null=True,
        blank=True,
        db_index=True,
        help_text='Uppercase normalized enrollment number for fast case-insensitive lookup.',
    )
    institute = models.CharField(max_length=100)
    course_or_branch = models.CharField(max_length=150, blank=True)
    source_file = models.CharField(max_length=100)
    clan = models.ForeignKey(
        Clan,
        on_delete=models.PROTECT,
        related_name='students',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['student_name']

    def save(self, *args, **kwargs):
        if self.enrollment_no:
            cleaned = self.enrollment_no.strip()
            self.enrollment_no = cleaned or None
            self.enrollment_no_key = cleaned.upper() if cleaned else None
        else:
            self.enrollment_no = None
            self.enrollment_no_key = None
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        enroll = self.enrollment_no or 'No Enrollment'
        return f'{self.student_name} ({enroll}) -> {self.clan.name}'
