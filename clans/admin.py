from django.contrib import admin

from .models import Clan, Student


@admin.register(Clan)
class ClanAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'accent_color', 'whatsapp_link', 'member_count')
    search_fields = ('name',)

    @admin.display(description='Members')
    def member_count(self, obj: Clan) -> int:
        return obj.students.count()


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = (
        'student_name',
        'enrollment_no',
        'clan',
        'institute',
        'course_or_branch',
        'source_file',
    )
    list_filter = ('clan', 'institute', 'source_file')
    search_fields = ('student_name', 'enrollment_no')
    readonly_fields = ('enrollment_no_key', 'created_at')
