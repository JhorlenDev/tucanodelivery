from django.test import SimpleTestCase

class HealthTests(SimpleTestCase):
    def test_health(self):
        response = self.client.get("/api/v1/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_delivery_logo_available_for_all_stations(self):
        response = self.client.get("/pdv/logo-tucano-delivery.png")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/png")
        response.close()

    def test_browser_icons_are_served_as_png(self):
        for asset in ("tucano-icone.png", "tucano-icone-escuro.png"):
            with self.subTest(asset=asset):
                response = self.client.get("/pdv/" + asset)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response["Content-Type"], "image/png")
                response.close()
