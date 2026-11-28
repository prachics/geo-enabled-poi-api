"""Tenant isolation: one tenant's key must never read, change, count or search another tenant's rows."""
from django.contrib.gis.geos import Point
from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from pois.models import PointOfInterest, Tenant

CENTER = {"lat": 40.7580, "lng": -74.0060, "radius_km": 5}


def client_for(tenant):
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {tenant.api_key}")
    return c


class TenantIsolationTest(APITestCase):
    def setUp(self):
        cache.clear()
        self.a = Tenant.objects.create(name="A", slug="a")
        self.b = Tenant.objects.create(name="B", slug="b")
        spot = Point(-74.0060, 40.7580, srid=4326)
        self.poi_a = PointOfInterest.objects.create(
            tenant=self.a, name="A cafe", category="restaurant", location=spot, rating=4
        )
        self.poi_b = PointOfInterest.objects.create(
            tenant=self.b, name="B cafe", category="restaurant", location=spot, rating=5
        )
        self.ca, self.cb = client_for(self.a), client_for(self.b)

    def names(self, response):
        return [r["name"] for r in response.data["results"]]

    def test_no_key_is_401(self):
        self.assertEqual(APIClient().get(reverse("pointofinterest-list")).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_wrong_key_is_401(self):
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION="Bearer nope")
        self.assertEqual(c.get(reverse("pointofinterest-list")).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_x_api_key_header_works(self):
        c = APIClient()
        r = c.get(reverse("pointofinterest-list"), HTTP_X_API_KEY=self.a.api_key)
        self.assertEqual(r.status_code, status.HTTP_200_OK)

    def test_inactive_tenant_is_401(self):
        Tenant.objects.filter(pk=self.a.pk).update(is_active=False)
        self.assertEqual(self.ca.get(reverse("pointofinterest-list")).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_list_shows_only_own_rows(self):
        r = self.ca.get(reverse("pointofinterest-list"))
        self.assertEqual([p["name"] for p in r.data], ["A cafe"])

    def test_radius_search_shows_only_own_rows(self):
        self.assertEqual(self.names(self.ca.get(reverse("pointofinterest-radius-search"), CENTER)), ["A cafe"])
        self.assertEqual(self.names(self.cb.get(reverse("pointofinterest-radius-search"), CENTER)), ["B cafe"])

    def test_cached_search_is_not_served_across_tenants(self):
        url = reverse("pointofinterest-radius-search")
        self.ca.get(url, CENTER)  # fills the cache for tenant A
        self.assertEqual(self.names(self.cb.get(url, CENTER)), ["B cafe"])

    def test_cached_list_is_not_served_across_tenants(self):
        url = reverse("pointofinterest-list")
        self.ca.get(url)
        self.assertEqual([p["name"] for p in self.cb.get(url).data], ["B cafe"])

    def test_stats_count_only_own_rows(self):
        PointOfInterest.objects.create(tenant=self.b, name="B2", category="park", location=Point(-74, 40.7, srid=4326))
        self.assertEqual(self.ca.get(reverse("pointofinterest-stats")).data["total_pois"], 1)
        self.assertEqual(self.cb.get(reverse("pointofinterest-stats")).data["total_pois"], 2)

    def test_other_tenants_row_is_404_for_read_update_delete(self):
        url = reverse("pointofinterest-detail", args=[self.poi_b.pk])
        self.assertEqual(self.ca.get(url).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.ca.patch(url, {"name": "hijack"}, format="json").status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.ca.delete(url).status_code, status.HTTP_404_NOT_FOUND)
        self.poi_b.refresh_from_db()
        self.assertEqual(self.poi_b.name, "B cafe")

    def test_create_is_owned_by_the_caller_and_body_cannot_override(self):
        body = {"name": "New", "category": "park", "coordinates": [-74.0, 40.7], "tenant": self.b.pk}
        r = self.ca.post(reverse("pointofinterest-list"), body, format="json")
        self.assertEqual(r.status_code, status.HTTP_201_CREATED)
        self.assertEqual(PointOfInterest.objects.get(name="New").tenant, self.a)

    def test_docs_and_health_stay_open(self):
        c = APIClient()
        self.assertEqual(c.get(reverse("schema")).status_code, status.HTTP_200_OK)
        self.assertEqual(c.get(reverse("health_check")).status_code, status.HTTP_200_OK)

    def test_schema_documents_the_bearer_scheme(self):
        schema = APIClient().get(reverse("schema") + "?format=json").content.decode()
        self.assertIn("TenantKey", schema)
