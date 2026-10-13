from django.test import TestCase
from django.urls import reverse

from .models import User


class RoleAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.vet = User.objects.create_user("vet1", password="pw12345!", role=User.Role.VET)
        cls.farmer = User.objects.create_user("farmer1", password="pw12345!", role=User.Role.FARMER)
        cls.norole = User.objects.create_user("nobody", password="pw12345!")

    def test_anonymous_is_sent_to_login(self):
        for name in ["home", "vet_dashboard", "farmer_dashboard"]:
            r = self.client.get(reverse(name))
            self.assertEqual(r.status_code, 302)
            self.assertIn(reverse("login"), r["Location"])

    def test_home_redirects_by_role(self):
        self.client.force_login(self.vet)
        self.assertRedirects(self.client.get(reverse("home")), reverse("vet_dashboard"))
        self.client.force_login(self.farmer)
        self.assertRedirects(self.client.get(reverse("home")), reverse("farmer_dashboard"))
        self.client.force_login(self.norole)
        self.assertRedirects(self.client.get(reverse("home")), reverse("no_role"))

    def test_vet_cannot_open_farmer_dashboard(self):
        self.client.force_login(self.vet)
        self.assertEqual(self.client.get(reverse("farmer_dashboard")).status_code, 403)

    def test_farmer_cannot_open_vet_dashboard(self):
        self.client.force_login(self.farmer)
        self.assertEqual(self.client.get(reverse("vet_dashboard")).status_code, 403)

    def test_each_role_opens_its_own_dashboard(self):
        self.client.force_login(self.vet)
        self.assertEqual(self.client.get(reverse("vet_dashboard")).status_code, 200)
        self.client.force_login(self.farmer)
        self.assertEqual(self.client.get(reverse("farmer_dashboard")).status_code, 200)
