import random
from pathlib import Path

import openpyxl
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from clans.management.commands.import_students import normalize_enrollment
from clans.models import Clan, Student

BCA_FILES = [
    ('BCA Final Year.xlsx', 'BCA', 'Final Year (5th Sem)'),
    ('BCA First Year.xlsx', 'BCA', 'First Year'),
    ('BCA Second Year.xlsx', 'BCA', 'Second Year'),
]


def parse_bca_workbook(file_path: Path, institute: str, course_or_branch: str) -> list[dict]:
    """Parse all sheets of a BCA workbook, returning deduplicated student dicts."""
    if not file_path.exists():
        raise CommandError(f'Excel file not found: {file_path}')

    wb = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
    seen_in_file: set[str] = set()
    students: list[dict] = []

    try:
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            for row in ws.iter_rows(values_only=True):
                if not row or len(row) < 3:
                    continue
                # Candidate rows always start with a numeric serial number in column 0.
                if not isinstance(row[0], (int, float)):
                    continue

                raw_enroll = row[1]
                raw_name = row[2]
                if not raw_name or not str(raw_name).strip():
                    continue

                enrollment_no = normalize_enrollment(raw_enroll)
                enrollment_key = enrollment_no.upper() if enrollment_no else None
                if enrollment_key is not None:
                    if enrollment_key in seen_in_file:
                        continue
                    seen_in_file.add(enrollment_key)

                students.append(
                    {
                        'student_name': ' '.join(str(raw_name).split()),
                        'enrollment_no': enrollment_no,
                        'enrollment_no_key': enrollment_key,
                        'institute': institute,
                        'course_or_branch': course_or_branch,
                        'source_file': file_path.name,
                    }
                )
        return students
    finally:
        wb.close()


class Command(BaseCommand):
    help = 'Append new BCA students from Excel files and randomly divide only them into the 4 clans.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--data-dir',
            type=str,
            default=str(settings.BASE_DIR),
            help='Directory containing the BCA Excel files.',
        )
        parser.add_argument(
            '--seed',
            type=int,
            default=None,
            help='Optional random seed for reproducible clan assignment.',
        )

    def handle(self, *args, **options):
        clans = list(Clan.objects.order_by('id'))
        if len(clans) != 4:
            raise CommandError(f'Expected 4 clans in database, found {len(clans)}.')

        data_dir = Path(options['data_dir'])
        existing_keys = set(
            Student.objects.exclude(enrollment_no_key__isnull=True).values_list(
                'enrollment_no_key', flat=True
            )
        )

        rng = random.Random(options['seed']) if options['seed'] is not None else random.SystemRandom()
        clan_offset = rng.randrange(len(clans))

        new_objects: list[Student] = []
        per_file_counts: list[tuple[str, int, int]] = []

        for filename, institute, course_or_branch in BCA_FILES:
            parsed = parse_bca_workbook(data_dir / filename, institute, course_or_branch)
            to_add = [
                row
                for row in parsed
                if row['enrollment_no_key'] is None or row['enrollment_no_key'] not in existing_keys
            ]
            for row in to_add:
                if row['enrollment_no_key'] is not None:
                    existing_keys.add(row['enrollment_no_key'])

            rng.shuffle(to_add)
            for row in to_add:
                assigned_clan = clans[clan_offset % len(clans)]
                clan_offset += 1
                new_objects.append(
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
            per_file_counts.append((filename, len(parsed), len(to_add)))

        if not new_objects:
            self.stdout.write(self.style.WARNING('No new students to add; all records already exist.'))
            return

        with transaction.atomic():
            Student.objects.bulk_create(new_objects, batch_size=500)

        for filename, total_parsed, added in per_file_counts:
            self.stdout.write(f'{filename}: {total_parsed} unique rows parsed, {added} newly added')

        self.stdout.write(self.style.SUCCESS(f'Added {len(new_objects)} new students without changing existing records:'))
        new_by_clan = {c.id: 0 for c in clans}
        for obj in new_objects:
            new_by_clan[obj.clan_id] += 1
        for clan in clans:
            self.stdout.write(
                f'  - {clan.name}: +{new_by_clan[clan.id]} new (now {clan.students.count()} total)'
            )
