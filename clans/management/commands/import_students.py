import random
from pathlib import Path

import openpyxl
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from clans.models import Clan, Student

CLAN_DEFINITIONS = [
    {
        'name': 'Wild Bunch',
        'slug': 'wild-bunch',
        'tagline': 'Untamed energy, bold spirit, unstoppable together.',
        'accent_color': '#f59e0b',
        'whatsapp_link': 'https://chat.whatsapp.com/JryAAgg2JOpAvKHRB3e3Bk?s=sw&p=a&iam=2',
    },
    {
        'name': 'Black Panther',
        'slug': 'black-panther',
        'tagline': 'Silent precision, fearless focus, unbreakable pride.',
        'accent_color': '#a855f7',
        'whatsapp_link': 'https://chat.whatsapp.com/DqSrGLl0LUb43V70ljG4uI?s=sw&p=a&iam=2',
    },
    {
        'name': 'Storm Wolves',
        'slug': 'storm-wolves',
        'tagline': 'Driven by thunder, united as a pack.',
        'accent_color': '#06b6d4',
        'whatsapp_link': 'https://chat.whatsapp.com/CpqExKLsMxpLefD1LAsqhN?s=sw&p=a&iam=2',
    },
    {
        'name': 'The Rebels',
        'slug': 'the-rebels',
        'tagline': 'Break the limits, lead the charge.',
        'accent_color': '#ef4444',
        'whatsapp_link': 'https://chat.whatsapp.com/ErdceuvW2Fv7RewVFqzfxV?s=sw&p=a&iam=2',
    },
]

DEFAULT_EXCEL_FILES = [
    ('ITI.xlsx', 'ITI'),
    ('JIT1.xlsx', 'JIT'),
    ('JITM1.xlsx', 'JITM'),
]

INVALID_ENROLLMENT_TOKENS = {'', 'NA', 'N/A', 'NONE', 'NULL', '-', '--'}


def normalize_enrollment(value) -> str | None:
    """Clean cell value and return None when enrollment number is missing/placeholder."""
    if value is None:
        return None
    text = str(value).strip()
    if text.upper() in INVALID_ENROLLMENT_TOKENS:
        return None
    return text


def parse_excel_file(file_path: Path, default_institute: str) -> list[dict]:
    """Read student rows from an Excel sheet by detecting the header row."""
    if not file_path.exists():
        raise CommandError(f'Excel file not found: {file_path}')

    wb = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
    try:
        ws = wb.active
        rows_iter = ws.iter_rows(values_only=True)

        header_map = None
        for row in rows_iter:
            if not row:
                continue
            normalized_cells = [str(cell).strip() if cell is not None else '' for cell in row]
            if 'Student_Name' in normalized_cells and 'Enrollment_No' in normalized_cells:
                header_map = {name: idx for idx, name in enumerate(normalized_cells) if name}
                break

        if header_map is None:
            raise CommandError(f'Could not find Student_Name / Enrollment_No headers in {file_path.name}')

        students = []
        name_idx = header_map['Student_Name']
        enroll_idx = header_map['Enrollment_No']
        inst_idx = header_map.get('InstituteName')
        course_idx = header_map.get('Course')
        branch_idx = header_map.get('Branch')

        for row in rows_iter:
            if not row:
                continue
            raw_name = row[name_idx] if name_idx < len(row) else None
            if raw_name is None or not str(raw_name).strip():
                continue

            student_name = str(raw_name).strip()
            raw_enroll = row[enroll_idx] if enroll_idx < len(row) else None
            enrollment_no = normalize_enrollment(raw_enroll)

            institute = default_institute
            if inst_idx is not None and inst_idx < len(row) and row[inst_idx]:
                institute = str(row[inst_idx]).strip()

            course_or_branch = ''
            if course_idx is not None and course_idx < len(row) and row[course_idx]:
                course_or_branch = str(row[course_idx]).strip()
            elif branch_idx is not None and branch_idx < len(row) and row[branch_idx]:
                course_or_branch = str(row[branch_idx]).strip()

            students.append(
                {
                    'student_name': student_name,
                    'enrollment_no': enrollment_no,
                    'enrollment_no_key': enrollment_no.upper() if enrollment_no else None,
                    'institute': institute,
                    'course_or_branch': course_or_branch,
                    'source_file': file_path.name,
                }
            )
        return students
    finally:
        wb.close()


class Command(BaseCommand):
    help = 'Import students from Excel files and randomly divide them into the 4 clans.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--data-dir',
            type=str,
            default=str(settings.BASE_DIR),
            help='Directory containing ITI.xlsx, JIT1.xlsx, and JITM1.xlsx.',
        )
        parser.add_argument(
            '--reset',
            action='store_true',
            help='Delete existing student records before importing and dividing into clans.',
        )
        parser.add_argument(
            '--seed',
            type=int,
            default=None,
            help='Optional random seed for reproducible clan assignment.',
        )

    def handle(self, *args, **options):
        if Student.objects.exists() and not options['reset']:
            raise CommandError(
                'Students already exist in the database. Pass --reset to wipe and re-divide all students.'
            )

        data_dir = Path(options['data_dir'])
        all_rows = []
        for filename, default_inst in DEFAULT_EXCEL_FILES:
            parsed = parse_excel_file(data_dir / filename, default_inst)
            self.stdout.write(f'Loaded {len(parsed)} students from {filename}')
            all_rows.extend(parsed)

        if not all_rows:
            raise CommandError('No student records found across the Excel files.')

        # Deduplicate safety check for non-null enrollment keys
        seen_keys = set()
        for row in all_rows:
            key = row['enrollment_no_key']
            if key is not None:
                if key in seen_keys:
                    raise CommandError(f'Duplicate enrollment number detected: {row["enrollment_no"]}')
                seen_keys.add(key)

        rng = random.Random(options['seed']) if options['seed'] is not None else random.SystemRandom()

        with transaction.atomic():
            if options['reset']:
                Student.objects.all().delete()

            clans = []
            for clan_def in CLAN_DEFINITIONS:
                clan, _ = Clan.objects.update_or_create(
                    slug=clan_def['slug'],
                    defaults={
                        'name': clan_def['name'],
                        'tagline': clan_def['tagline'],
                        'accent_color': clan_def['accent_color'],
                        'whatsapp_link': clan_def['whatsapp_link'],
                    },
                )
                clans.append(clan)

            # Stratify by (source_file, has_enrollment) so every clan receives
            # a truly random yet balanced share from each Excel list.
            buckets: dict[tuple[str, bool], list[dict]] = {}
            for row in all_rows:
                bucket_key = (row['source_file'], row['enrollment_no_key'] is not None)
                buckets.setdefault(bucket_key, []).append(row)

            student_objects = []
            clan_offset = rng.randrange(len(clans))
            for bucket_rows in buckets.values():
                rng.shuffle(bucket_rows)
                for row in bucket_rows:
                    assigned_clan = clans[clan_offset % len(clans)]
                    clan_offset += 1
                    student_objects.append(
                        Student(
                            student_name=row['student_name'],
                            enrollment_no=row['enrollment_no'],
                            enrollment_no_key=row['enrollment_no_key'],
                            institute=row['institute'],
                            course_or_branch=row['course_or_branch'],
                            source_file=row['source_file'],
                            clan=assigned_clan,
                        )
                    )

            Student.objects.bulk_create(student_objects, batch_size=500)

        self.stdout.write(self.style.SUCCESS(f'Successfully imported and divided {len(student_objects)} students:'))
        for clan in clans:
            total = clan.students.count()
            with_enroll = clan.students.exclude(enrollment_no_key__isnull=True).count()
            self.stdout.write(f'  - {clan.name}: {total} total ({with_enroll} with enrollment no.)')
