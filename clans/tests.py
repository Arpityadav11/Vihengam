from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from clans.models import Clan, Student


class ClanLookupTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.wild = Clan.objects.create(
            name='Wild Bunch',
            slug='wild-bunch',
            tagline='Untamed energy',
            accent_color='#f59e0b',
            whatsapp_link='https://chat.whatsapp.com/JryAAgg2JOpAvKHRB3e3Bk?s=sw&p=a&iam=2',
        )
        cls.panther = Clan.objects.create(
            name='Black Panther',
            slug='black-panther',
            tagline='Fearless focus',
            accent_color='#a855f7',
            whatsapp_link='https://chat.whatsapp.com/DqSrGLl0LUb43V70ljG4uI?s=sw&p=a&iam=2',
        )
        cls.student_jit = Student.objects.create(
            student_name='Aadarsh Billore',
            enrollment_no='0805CS211001',
            institute='JIT',
            course_or_branch='B. Tech.',
            source_file='JIT1.xlsx',
            clan=cls.wild,
        )
        cls.student_no_enroll = Student.objects.create(
            student_name='No Enrollment Student',
            enrollment_no=None,
            institute='JITM',
            course_or_branch='',
            source_file='JITM1.xlsx',
            clan=cls.panther,
        )

    def test_initial_page_shows_no_error_or_result(self):
        response = self.client.get(reverse('clans:index'))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'Invalid enrollment number')
        self.assertNotContains(response, 'Your Assigned Clan')

    def test_valid_enrollment_lookup_exact_and_case_insensitive(self):
        for query in ('0805CS211001', '  0805cs211001  '):
            response = self.client.get(reverse('clans:index'), {'enrollment_no': query})
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, 'Wild Bunch')
            self.assertContains(response, 'Aadarsh Billore')
            self.assertContains(response, '/clan-images/wild-bunch.jpg')
            self.assertContains(response, 'https://chat.whatsapp.com/JryAAgg2JOpAvKHRB3e3Bk?s=sw&amp;p=a&amp;iam=2')
            self.assertContains(response, 'Join Wild Bunch WhatsApp Group')
            self.assertNotContains(response, 'Invalid enrollment number')

    def test_invalid_enrollment_shows_error_message(self):
        for bad_query in ('WRONG999', '', '   ', 'NA'):
            response = self.client.get(reverse('clans:index'), {'enrollment_no': bad_query})
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, 'Invalid enrollment number')
            self.assertNotContains(response, 'Your Assigned Clan')

    def test_api_lookup_valid_and_invalid(self):
        ok_resp = self.client.get(reverse('clans:api_lookup'), {'enrollment_no': '0805cs211001'})
        self.assertEqual(ok_resp.status_code, 200)
        self.assertEqual(ok_resp.json()['clan']['name'], 'Wild Bunch')
        self.assertEqual(ok_resp.json()['clan']['image_url'], '/clan-images/wild-bunch.jpg')
        self.assertEqual(
            ok_resp.json()['clan']['whatsapp_link'],
            'https://chat.whatsapp.com/JryAAgg2JOpAvKHRB3e3Bk?s=sw&p=a&iam=2',
        )

        bad_resp = self.client.get(reverse('clans:api_lookup'), {'enrollment_no': 'DOESNOTEXIST'})
        self.assertEqual(bad_resp.status_code, 404)
        self.assertIn('Invalid enrollment number', bad_resp.json()['error'])

    def test_clan_images_served_and_unknown_returns_404(self):
        for slug in ('wild-bunch', 'black-panther', 'storm-wolves', 'the-rebels'):
            resp = self.client.get(reverse('clans:clan_image', args=[slug]))
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp['Content-Type'], 'image/jpeg')
            resp.close()

        bad_img = self.client.get(reverse('clans:clan_image', args=['unknown-clan']))
        self.assertEqual(bad_img.status_code, 404)

    def test_add_extra_students_preserves_existing_and_is_idempotent(self):
        Clan.objects.create(name='Storm Wolves', slug='storm-wolves', accent_color='#06b6d4')
        Clan.objects.create(name='The Rebels', slug='the-rebels', accent_color='#ef4444')
        existing_clan_id = self.student_jit.clan_id

        call_command('add_extra_students', seed=42)
        self.student_jit.refresh_from_db()
        self.assertEqual(self.student_jit.clan_id, existing_clan_id)
        count_after_first = Student.objects.count()
        self.assertEqual(count_after_first, 2 + 267)

        # Running again must not duplicate or change any assignments
        call_command('add_extra_students', seed=99)
        self.assertEqual(Student.objects.count(), count_after_first)
