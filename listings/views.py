import logging
import africastalking
from django.conf import settings
from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import House

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Africa's Talking SDK initialisation
# ---------------------------------------------------------------------------
africastalking.initialize(
    username=settings.AT_USERNAME,
    api_key=settings.AT_API_KEY,
)
sms_service = africastalking.SMS


# ---------------------------------------------------------------------------
# Budget ranges for filtering
# ---------------------------------------------------------------------------
BUDGET_RANGES = [
    ('0-999999',   'Any budget'),
    ('0-5000',     'Under KES 5,000'),
    ('5001-10000', 'KES 5,001 – 10,000'),
    ('10001-20000', 'KES 10,001 – 20,000'),
    ('20001-50000', 'KES 20,001 – 50,000'),
    ('50001-999999', 'Above KES 50,000'),
]


def _parse_budget(budget_code: str) -> tuple[int, int]:
    """Return (min_rent, max_rent) for a budget code string like '5001-10000'."""
    try:
        lo, hi = budget_code.split('-')
        return int(lo), int(hi)
    except (ValueError, AttributeError):
        return 0, 999999


# ---------------------------------------------------------------------------
# Helper: send SMS to the seeker AND notify the landlord
# ---------------------------------------------------------------------------
def _send_connection_sms(seeker_phone: str, house: House) -> None:
    """
    Sends two SMS messages:
      1. To the seeker  – landlord contact details.
      2. To the landlord – a heads-up that someone is interested.
    """
    seeker_msg = (
        f"PataBoma: You showed interest in a {house.get_house_type_display()} "
        f"in {house.get_area_display()} ({house.get_town_display()}) at KES {house.rent_per_month:,}/mo.\n"
        f"Contact landlord {house.landlord_name} on {house.landlord_phone}.\n"
        f"Good luck! *789*5961#"
    )

    landlord_msg = (
        f"PataBoma Alert: Someone is interested in your "
        f"{house.get_house_type_display()} listed at KES {house.rent_per_month:,}/mo. "
        f"They will call you soon. Reply STOP to opt out."
    )

    landlord_e164 = house.get_landlord_phone_e164()

    try:
        sms_service.send(message=seeker_msg, recipients=[seeker_phone])
        logger.info("SMS sent to seeker %s for house %s", seeker_phone, house.pk)
    except Exception as exc:
        logger.error("Failed to SMS seeker %s: %s", seeker_phone, exc)

    try:
        sms_service.send(message=landlord_msg, recipients=[landlord_e164])
        logger.info("SMS sent to landlord %s for house %s", landlord_e164, house.pk)
    except Exception as exc:
        logger.error("Failed to SMS landlord %s: %s", landlord_e164, exc)


# ---------------------------------------------------------------------------
# USSD session state helpers
# ---------------------------------------------------------------------------
def _parse_input(text: str) -> list[str]:
    """Split the cumulative USSD text into individual responses."""
    return [part for part in text.split('*') if part != '']


def _get_distinct_towns() -> list[str]:
    """Return a sorted list of towns that have available listings."""
    raw = House.objects.filter(is_available=True).values_list('town', flat=True)
    # Use set to deduplicate, then sort
    towns = sorted(set(raw), key=lambda t: (dict(House.TOWN_CHOICES).get(t, t), t))
    return towns


def _get_areas_for_town(town_code: str) -> list[str]:
    """Return a sorted list of areas for a given town."""
    raw = House.objects.filter(is_available=True, town=town_code).values_list('area', flat=True)
    seen = set()
    result = []
    for area in raw:
        if area not in seen:
            seen.add(area)
            result.append(area)
    area_display = dict(House.AREA_CHOICES)
    result.sort(key=lambda a: area_display.get(a, a))
    return result


def _get_distinct_types(town_code: str, area_code: str, min_rent: int = 0, max_rent: int = 999999) -> list[str]:
    """Return a deduplicated list of house types available."""
    raw = (
        House.objects
        .filter(is_available=True, town=town_code, area=area_code,
                rent_per_month__gte=min_rent, rent_per_month__lte=max_rent)
        .values_list('house_type', flat=True)
    )
    seen = set()
    result = []
    for htype in raw:
        if htype not in seen:
            seen.add(htype)
            result.append(htype)
    return result


def _build_town_menu() -> str:
    """Build the town selection menu."""
    towns = _get_distinct_towns()
    town_display = dict(House.TOWN_CHOICES)
    lines = ["CON Select your town:"]
    for idx, town_code in enumerate(towns, start=1):
        count = House.objects.filter(is_available=True, town=town_code).count()
        lines.append(f"{idx}. {town_display.get(town_code, town_code)} ({count})")
    lines.append("0. Back")
    return '\n'.join(lines)


def _build_area_menu(town_code: str) -> str:
    """Build the area selection menu for a specific town."""
    areas = _get_areas_for_town(town_code)
    area_display = dict(House.AREA_CHOICES)
    town_display = dict(House.TOWN_CHOICES).get(town_code, town_code)
    lines = [f"CON Select area in {town_display}:"]
    for idx, area_code in enumerate(areas, start=1):
        count = House.objects.filter(is_available=True, town=town_code, area=area_code).count()
        lines.append(f"{idx}. {area_display.get(area_code, area_code)} ({count})")
    lines.append("0. Back")
    return '\n'.join(lines)


def _build_budget_menu() -> str:
    """Build the budget selection menu."""
    lines = ["CON Select your budget:"]
    for idx, (code, label) in enumerate(BUDGET_RANGES, start=1):
        lines.append(f"{idx}. {label}")
    lines.append("0. Back")
    return '\n'.join(lines)


def _build_type_menu(town_code: str, area_code: str, min_rent: int = 0, max_rent: int = 999999) -> str:
    """Build the house-type menu for a given area and budget."""
    types = _get_distinct_types(town_code, area_code, min_rent, max_rent)
    
    if not types:
        area_name = dict(House.AREA_CHOICES).get(area_code, area_code)
        town_name = dict(House.TOWN_CHOICES).get(town_code, town_code)
        return (f"END Sorry, no houses available in {area_name}, {town_name}\n"
                f"within that budget range.\n"
                f"Try another budget or area: *789*5961#")

    type_display = dict(House.HOUSE_TYPES)
    area_name = dict(House.AREA_CHOICES).get(area_code, area_code)
    
    # Filter types that have houses in the budget range
    valid_types = []
    for htype in types:
        qs = House.objects.filter(is_available=True, town=town_code, area=area_code, 
                                  house_type=htype, rent_per_month__gte=min_rent, 
                                  rent_per_month__lte=max_rent)
        if qs.exists():
            min_p = qs.order_by('rent_per_month').first().rent_per_month
            valid_types.append((htype, min_p))
    
    if not valid_types:
        town_name = dict(House.TOWN_CHOICES).get(town_code, town_code)
        area_name = dict(House.AREA_CHOICES).get(area_code, area_code)
        return (
            f"END Sorry, no houses available in {area_name}, {town_name}"
            f"\nwithin that budget range."
            f"\nTry another budget or area: *789*5961#"
        )
    
    lines = [f"CON Houses in {area_name}:\nSelect type:"]
    for idx, (htype, min_p) in enumerate(valid_types, start=1):
        lines.append(f"{idx}. {type_display.get(htype, htype)} (fr KES {min_p:,})")
    lines.append("0. Back")
    return '\n'.join(lines)


def _build_listings_menu(town_code: str, area_code: str, house_type: str,
                         min_rent: int = 0, max_rent: int = 999999) -> tuple[str, list[House]]:
    """Return the listings menu string and the queryset list."""
    houses = list(
        House.objects.filter(
            is_available=True, town=town_code, area=area_code, house_type=house_type,
            rent_per_month__gte=min_rent, rent_per_month__lte=max_rent,
        ).order_by('rent_per_month')[:5]
    )
    if not houses:
        return "END Sorry, no listings found. Try again: *789*5961#", []

    lines = ["CON Available houses (select to connect):"]
    for idx, house in enumerate(houses, start=1):
        lines.append(f"{idx}. KES {house.rent_per_month:,}/mo - {house.title[:28]}")
    lines.append("0. Back")
    return '\n'.join(lines), houses


def _get_alternative_areas(town_code: str, min_rent: int, max_rent: int) -> str:
    """Get a message suggesting alternative areas when no results found."""
    areas = _get_areas_for_town(town_code)
    if not areas:
        return "No other areas available in this town."
    
    alternatives = []
    for area in areas[:3]:  # Show max 3 alternatives
        count = House.objects.filter(is_available=True, town=town_code, area=area,
                                    rent_per_month__gte=min_rent, 
                                    rent_per_month__lte=max_rent).count()
        if count > 0:
            alternatives.append(dict(House.AREA_CHOICES).get(area, area))
    
    if alternatives:
        return f"Try: {', '.join(alternatives)}"
    return "Try a different budget range."


# ---------------------------------------------------------------------------
# Main USSD callback view
# ---------------------------------------------------------------------------
@csrf_exempt
@require_POST
def ussd_callback(request):
    """
    Africa's Talking USSD callback endpoint.

    Session flow (with town first):
      Level 0  → Main menu
      Level 1  → Town selection
      Level 2  → Area selection
      Level 3  → Budget selection
      Level 4  → House-type selection
      Level 5  → Listings display
      Level 6  → Connect (sends SMS)
    """
    session_id   = request.POST.get('sessionId', '')
    service_code = request.POST.get('serviceCode', '')
    phone_number = request.POST.get('phoneNumber', '')
    text         = request.POST.get('text', '')

    logger.info(
        "USSD | session=%s phone=%s text=%r",
        session_id, phone_number, text,
    )

    parts = _parse_input(text)
    level = len(parts)

    # ------------------------------------------------------------------
    # Level 0 – Welcome / main menu
    # ------------------------------------------------------------------
    if level == 0:
        response = (
            "CON Welcome to PataBoma!\n"
            "Find affordable houses across Kenya.\n"
            "1. Search for a House\n"
            "2. About PataBoma\n"
            "0. Exit"
        )

    # ------------------------------------------------------------------
    # Level 1 – User chose from main menu
    # ------------------------------------------------------------------
    elif level == 1:
        choice = parts[0]
        if choice == '1':
            response = _build_town_menu()
        elif choice == '2':
            response = (
                "END PataBoma connects you to affordable\n"
                "rental houses via USSD - no internet needed.\n"
                "Dial *789*5961# anytime to search."
            )
        elif choice == '0':
            response = "END Thank you for using PataBoma. Kaa salama!"
        else:
            response = "END Invalid option. Dial *789*5961# to try again."

    # ------------------------------------------------------------------
    # Level 2 – User selected a town → show areas
    # ------------------------------------------------------------------
    elif level == 2 and parts[0] == '1':
        town_choice = parts[1]
        if town_choice == '0':
            response = (
                "CON Welcome to PataBoma!\n"
                "1. Search for a House\n"
                "2. About PataBoma\n"
                "0. Exit"
            )
        else:
            towns = _get_distinct_towns()
            try:
                idx = int(town_choice) - 1
                selected_town = towns[idx]
                response = _build_area_menu(selected_town)
            except (ValueError, IndexError):
                response = "END Invalid selection. Dial *789*5961# to try again."

    # ------------------------------------------------------------------
    # Level 3 – User selected an area → show budget menu
    # ------------------------------------------------------------------
    elif level == 3 and parts[0] == '1':
        town_choice = parts[1]
        area_choice = parts[2]

        if area_choice == '0':
            response = _build_town_menu()
        else:
            towns = _get_distinct_towns()
            try:
                town_idx = int(town_choice) - 1
                selected_town = towns[town_idx]
                
                areas = _get_areas_for_town(selected_town)
                area_idx = int(area_choice) - 1
                _ = areas[area_idx]  # validate
                
                response = _build_budget_menu()
            except (ValueError, IndexError):
                response = "END Invalid selection. Dial *789*5961# to try again."

    # ------------------------------------------------------------------
    # Level 4 – User selected a budget → show house types
    # ------------------------------------------------------------------
    elif level == 4 and parts[0] == '1':
        town_choice   = parts[1]
        area_choice   = parts[2]
        budget_choice = parts[3]

        if budget_choice == '0':
            towns = _get_distinct_towns()
            try:
                town_idx = int(town_choice) - 1
                selected_town = towns[town_idx]
                response = _build_area_menu(selected_town)
            except:
                response = _build_town_menu()
        else:
            towns = _get_distinct_towns()
            try:
                town_idx = int(town_choice) - 1
                selected_town = towns[town_idx]
                
                areas = _get_areas_for_town(selected_town)
                area_idx = int(area_choice) - 1
                selected_area = areas[area_idx]
                
                # Resolve budget
                b_idx = int(budget_choice) - 1
                budget_code = BUDGET_RANGES[b_idx][0]
                min_rent, max_rent = _parse_budget(budget_code)

                response = _build_type_menu(selected_town, selected_area, min_rent, max_rent)
            except (ValueError, IndexError):
                response = "END Invalid selection. Dial *789*5961# to try again."

    # ------------------------------------------------------------------
    # Level 5 – User selected a house type → show listings
    # ------------------------------------------------------------------
    elif level == 5 and parts[0] == '1':
        town_choice   = parts[1]
        area_choice   = parts[2]
        budget_choice = parts[3]
        type_choice   = parts[4]

        if type_choice == '0':
            response = _build_budget_menu()
        else:
            towns = _get_distinct_towns()
            try:
                town_idx = int(town_choice) - 1
                selected_town = towns[town_idx]
                
                areas = _get_areas_for_town(selected_town)
                area_idx = int(area_choice) - 1
                selected_area = areas[area_idx]
                
                b_idx = int(budget_choice) - 1
                budget_code = BUDGET_RANGES[b_idx][0]
                min_rent, max_rent = _parse_budget(budget_code)

                available_types = _get_distinct_types(selected_town, selected_area, min_rent, max_rent)
                type_idx = int(type_choice) - 1
                selected_type = available_types[type_idx]

                response, _ = _build_listings_menu(selected_town, selected_area, selected_type, min_rent, max_rent)
            except (ValueError, IndexError):
                response = "END Invalid selection. Dial *789*5961# to try again."

    # ------------------------------------------------------------------
    # Level 6 – User selected a specific listing → send SMS
    # ------------------------------------------------------------------
    elif level == 6 and parts[0] == '1':
        town_choice   = parts[1]
        area_choice   = parts[2]
        budget_choice = parts[3]
        type_choice   = parts[4]
        house_choice  = parts[5]

        if house_choice == '0':
            # Go back to type menu
            towns = _get_distinct_towns()
            try:
                town_idx = int(town_choice) - 1
                selected_town = towns[town_idx]
                
                areas = _get_areas_for_town(selected_town)
                area_idx = int(area_choice) - 1
                selected_area = areas[area_idx]
                
                b_idx = int(budget_choice) - 1
                budget_code = BUDGET_RANGES[b_idx][0]
                min_rent, max_rent = _parse_budget(budget_code)
                
                response = _build_type_menu(selected_town, selected_area, min_rent, max_rent)
            except:
                response = _build_budget_menu()
        else:
            try:
                towns = _get_distinct_towns()
                town_idx = int(town_choice) - 1
                selected_town = towns[town_idx]
                
                areas = _get_areas_for_town(selected_town)
                area_idx = int(area_choice) - 1
                selected_area = areas[area_idx]
                
                b_idx = int(budget_choice) - 1
                budget_code = BUDGET_RANGES[b_idx][0]
                min_rent, max_rent = _parse_budget(budget_code)

                available_types = _get_distinct_types(selected_town, selected_area, min_rent, max_rent)
                type_idx = int(type_choice) - 1
                selected_type = available_types[type_idx]

                houses = list(
                    House.objects.filter(
                        is_available=True,
                        town=selected_town,
                        area=selected_area,
                        house_type=selected_type,
                        rent_per_month__gte=min_rent,
                        rent_per_month__lte=max_rent,
                    ).order_by('rent_per_month')[:5]
                )
                house_idx = int(house_choice) - 1
                selected_house = houses[house_idx]

                # Fire the SMS
                _send_connection_sms(phone_number, selected_house)

                response = (
                    f"END Great! We've sent the landlord's contact\n"
                    f"({selected_house.landlord_name}: {selected_house.landlord_phone})\n"
                    f"to your phone via SMS.\n"
                    f"The landlord has also been notified.\n"
                    f"Good luck! - PataBoma"
                )
            except (ValueError, IndexError):
                response = "END Invalid selection. Dial *789*5961# to try again."

    # ------------------------------------------------------------------
    # Fallback
    # ------------------------------------------------------------------
    else:
        response = "END Session error. Please dial *789*5961# to start again."

    return HttpResponse(response, content_type='text/plain')
