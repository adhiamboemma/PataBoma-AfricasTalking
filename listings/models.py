from django.db import models


class House(models.Model):
    """
    Represents a rental property listing that is NOT on big websites.
    These are the 'hidden' houses found via word-of-mouth or TO LET signs.
    """

    TOWN_CHOICES = [
        ('nairobi', 'Nairobi'),
        ('kisumu', 'Kisumu'),
        ('nakuru', 'Nakuru'),
        ('eldoret', 'Eldoret'),
        ('mombasa', 'Mombasa'),
    ]

    HOUSE_TYPES = [
        ('single', 'Single Room'),
        ('bedsitter', 'Bedsitter'),
        ('studio', 'Studio'),
        ('one_bedroom', '1 Bedroom'),
        ('two_bedroom', '2 Bedroom'),
        ('three_bedroom', '3 Bedroom'),
        ('four_bedroom', '4 Bedroom'),
        ('five_bedroom', '5 Bedroom'),
        ('maisonette', 'Maisonette'),
        ('bungalow', 'Bungalow'),
    ]

    AREA_CHOICES = [
        # Nairobi areas
        ('roysambu', 'Roysambu'),
        ('kasarani', 'Kasarani'),
        ('zimmerman', 'Zimmerman'),
        ('githurai', 'Githurai'),
        ('clay_city', 'Clay City'),
        ('mirema', 'Mirema'),
        ('lucky_summer', 'Lucky Summer'),
        ('ruai', 'Ruai'),
        ('kariobangi', 'Kariobangi'),
        ('dandora', 'Dandora'),
        # Kisumu areas
        ('kisumu_central', 'Kisumu Central'),
        ('milimani', 'Milimani'),
        ('nyalenda', 'Nyalenda'),
        ('kondele', 'Kondele'),
        # Nakuru areas
        ('nakuru_town', 'Nakuru Town'),
        ('bahati', 'Bahati'),
        ('knh', 'Kenyatta Avenue'),
        ('shabani', 'Shabani'),
        # Eldoret areas
        ('eldoret_central', 'Eldoret Central'),
        ('kampala_road', 'Kampala Road'),
        # Mombasa areas
        ('mombasa_central', 'Mombasa Central'),
        ('nyali', 'Nyali'),
        ('changamwe', 'Changamwe'),
    ]

    title = models.CharField(max_length=200, help_text="Short description, e.g. 'Spacious 1BR near Roysambu Stage'")
    town = models.CharField(max_length=20, choices=TOWN_CHOICES, default='nairobi', help_text="Town/City")
    house_type = models.CharField(max_length=20, choices=HOUSE_TYPES, default='one_bedroom')
    area = models.CharField(max_length=50, choices=AREA_CHOICES, default='roysambu', help_text="Area within town")
    rent_per_month = models.PositiveIntegerField(help_text="Monthly rent in KES")
    landlord_name = models.CharField(max_length=100)
    landlord_phone = models.CharField(max_length=15, help_text="Format: 07XXXXXXXX or +2547XXXXXXXX")
    description = models.TextField(blank=True, help_text="Extra details: water, electricity, parking, etc.")
    is_available = models.BooleanField(default=True, help_text="Uncheck when house is taken")
    date_listed = models.DateTimeField(auto_now_add=True)
    date_updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['rent_per_month']
        verbose_name = 'House Listing'
        verbose_name_plural = 'House Listings'

    def __str__(self):
        return f"{self.get_house_type_display()} in {self.get_area_display()} - KES {self.rent_per_month:,}/mo"

    def get_landlord_phone_e164(self):
        """Normalize phone number to E.164 format for Africa's Talking SMS."""
        phone = self.landlord_phone.strip().replace(' ', '').replace('-', '')
        if phone.startswith('0'):
            return '+254' + phone[1:]
        elif phone.startswith('254'):
            return '+' + phone
        elif phone.startswith('+254'):
            return phone
        return phone
