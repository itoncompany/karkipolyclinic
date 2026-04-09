from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from Pharmacy.models import PharmacyStore, Product


class PharmacyPublicViewsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        pharmacist = User.objects.create_user(
            username='pharmacist',
            password='testpass123',
        )
        store = PharmacyStore.objects.create(
            user=pharmacist,
            name='Karki Pharmacy',
            phone='9800000000',
            email='pharmacy@example.com',
        )
        cls.product = Product.objects.create(
            pharmacy=store,
            category='general',
            name='Paracetamol',
            manufacturer='Karki Labs',
            price='120.00',
            original_price='150.00',
            stock_quantity=12,
            image=SimpleUploadedFile('product.jpg', b'filecontent', content_type='image/jpeg'),
        )

    def test_shop_page_lists_public_products(self):
        response = self.client.get(reverse('Pharmacy:shop-products'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.product.name)

    def test_product_detail_page_renders(self):
        response = self.client.get(reverse('Pharmacy:product-detail', args=[self.product.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.product.name)
