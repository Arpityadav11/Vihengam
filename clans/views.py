from django.conf import settings
from django.db.models import Count
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_GET

from .models import Clan, Student

INVALID_TOKENS = {'', 'NA', 'N/A', 'NONE', 'NULL', '-', '--'}

CLAN_IMAGE_FILES = {
    'wild-bunch': 'wild-bunch.jpg',
    'black-panther': 'black-panther.jpg',
    'storm-wolves': 'storm-wolves.jpg',
    'the-rebels': 'the-rebels.jpg',
}


def _lookup_student(raw_enrollment: str):
    """Look up a student by normalized enrollment number, returning (student, error_message)."""
    cleaned = (raw_enrollment or '').strip()
    if cleaned.upper() in INVALID_TOKENS:
        return None, 'Invalid enrollment number. Please enter a valid enrollment number.'

    student = (
        Student.objects.select_related('clan')
        .filter(enrollment_no_key=cleaned.upper())
        .first()
    )
    if student is None:
        return (
            None,
            f'Invalid enrollment number. No student found matching "{cleaned}".',
        )
    return student, None


def index(request):
    """Render the clan lookup page and handle enrollment number searches."""
    query = None
    searched = False
    student = None
    error_message = None

    if request.method == 'POST':
        searched = True
        query = request.POST.get('enrollment_no', '')
        student, error_message = _lookup_student(query)
    elif 'enrollment_no' in request.GET:
        searched = True
        query = request.GET.get('enrollment_no', '')
        student, error_message = _lookup_student(query)

    clans = Clan.objects.annotate(member_count=Count('students')).order_by('id')
    total_students = sum(c.member_count for c in clans)

    context = {
        'query': (query or '').strip(),
        'searched': searched,
        'student': student,
        'error_message': error_message,
        'clans': clans,
        'total_students': total_students,
    }
    return render(request, 'clans/index.html', context)


@require_GET
def api_lookup(request):
    """JSON endpoint to look up a student's clan by enrollment number."""
    raw = request.GET.get('enrollment_no', '')
    student, error_message = _lookup_student(raw)
    if error_message:
        return JsonResponse(
            {'found': False, 'error': error_message},
            status=404 if raw.strip().upper() not in INVALID_TOKENS else 400,
        )

    return JsonResponse(
        {
            'found': True,
            'student_name': student.student_name,
            'enrollment_no': student.enrollment_no,
            'institute': student.institute,
            'course_or_branch': student.course_or_branch,
            'clan': {
                'name': student.clan.name,
                'slug': student.clan.slug,
                'tagline': student.clan.tagline,
                'accent_color': student.clan.accent_color,
                'image_url': reverse('clans:clan_image', args=[student.clan.slug]),
                'whatsapp_link': student.clan.whatsapp_link,
            },
        }
    )


@require_GET
def clan_image(request, slug: str):
    """Serve the logo image for a given clan from the clan_images directory."""
    filename = CLAN_IMAGE_FILES.get(slug)
    if not filename:
        raise Http404('Clan image not found.')

    image_path = settings.BASE_DIR / 'clan_images' / filename
    if not image_path.is_file():
        raise Http404('Clan image file is missing.')

    response = FileResponse(open(image_path, 'rb'), content_type='image/jpeg')
    response['Cache-Control'] = 'public, max-age=86400'
    return response
