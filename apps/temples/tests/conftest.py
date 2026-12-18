from decimal import Decimal

import pytest

from .factories import DeityFactory, RegionFactory, TempleFactory, TempleGroupFactory


@pytest.fixture
def catalog(db):
    """Three published temples (two Shiva, one Vishnu), one unpublished, and a group."""
    shiva = DeityFactory(code="Shiva", label={"en": "Shiva", "hi": "शिव", "ta": "சிவன்"})
    vishnu = DeityFactory(code="Vishnu", label={"en": "Vishnu", "hi": "विष्णु"})
    south = RegionFactory(code="south", label={"en": "South India"})
    north = RegionFactory(code="north", label={"en": "North India"})
    thanjavur = TempleFactory(
        slug="brihadeeswarar",
        deity=shiva,
        region=south,
        latitude=Decimal("10.782700"),
        longitude=Decimal("79.131800"),
        name={"en": "Brihadeeswarar Temple", "ta": "தஞ்சை பெரிய கோயில்"},
        sort_order=2,
    )
    kashi = TempleFactory(
        slug="kashi",
        deity=shiva,
        region=north,
        latitude=Decimal("25.310900"),
        longitude=Decimal("83.010700"),
        name={"en": "Kashi Vishwanath Temple", "hi": "काशी विश्वनाथ मंदिर"},
        era_kind="dated",
        era_year=1780,
        sort_order=1,
    )
    tirupati = TempleFactory(
        slug="tirupati",
        deity=vishnu,
        region=south,
        latitude=Decimal("13.683300"),
        longitude=Decimal("79.347200"),
        name={"en": "Sri Venkateswara Temple"},
        tag={"en": "Tirupati"},
        sort_order=0,
    )
    hidden = TempleFactory(slug="draft-temple", deity=vishnu, region=north, is_published=False)
    group = TempleGroupFactory(slug="jyotirlinga", name={"en": "12 Jyotirlingas"}, members=[kashi])
    return {"thanjavur": thanjavur, "kashi": kashi, "tirupati": tirupati, "hidden": hidden, "group": group}
