from decimal import Decimal

import factory

from apps.temples.models import ArchitectureStyle, Deity, OpeningWindow, Region, ScheduleEntry, Temple, TempleGroup


def localized(en: str, **others) -> dict:
    return {"en": en, **others}


class DeityFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Deity
        django_get_or_create = ["code"]

    code = factory.Sequence(lambda n: f"Deity{n}")
    icon = "🔱"
    label = factory.LazyAttribute(lambda o: localized(o.code))


class RegionFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Region
        django_get_or_create = ["code"]

    code = factory.Sequence(lambda n: f"region{n}")
    label = factory.LazyAttribute(lambda o: localized(o.code.title()))


class ArchitectureStyleFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = ArchitectureStyle
        django_get_or_create = ["code"]

    code = "dravidian"
    label = factory.LazyAttribute(lambda o: localized(o.code.title()))


class TempleFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Temple
        skip_postgeneration_save = True

    slug = factory.Sequence(lambda n: f"temple-{n}")
    name = factory.LazyAttribute(lambda o: localized(f"{o.slug.title()} Temple"))
    tag = None
    location = factory.LazyFunction(lambda: localized("Somewhere, India"))
    description = factory.LazyFunction(lambda: localized("A sacred place."))
    history = factory.LazyFunction(lambda: localized("Ancient and revered."))
    festival_names = factory.LazyFunction(lambda: {"en": ["Brahmotsavam"]})
    deity = factory.SubFactory(DeityFactory, code="Shiva", label={"en": "Shiva", "hi": "शिव"})
    region = factory.SubFactory(RegionFactory, code="south", label={"en": "South India"})
    architecture = factory.SubFactory(ArchitectureStyleFactory)
    latitude = Decimal("13.000000")
    longitude = Decimal("80.000000")
    era_kind = "dated"
    era_year = 1010
    era_circa = False
    best_month_from = 10
    best_month_to = 3
    dress_code = "modest"
    tint_from = "#F9C46B"
    tint_to = "#D9631E"
    silhouette = 0
    is_published = True

    @factory.post_generation
    def open_hours(self, create, extracted, **kwargs):
        windows = extracted if extracted is not None else [("06:00", "12:00"), ("16:00", "21:00")]
        if create:
            for i, (opens, closes) in enumerate(windows):
                OpeningWindow.objects.create(temple=self, opens_at=opens, closes_at=closes, position=i)

    @factory.post_generation
    def schedule(self, create, extracted, **kwargs):
        if create:
            for i, (event, time) in enumerate(extracted or [("open", "06:00"), ("close", "21:00")]):
                ScheduleEntry.objects.create(temple=self, event=event, time=time, position=i)


class TempleGroupFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = TempleGroup
        skip_postgeneration_save = True

    slug = factory.Sequence(lambda n: f"group-{n}")
    name = factory.LazyAttribute(lambda o: localized(o.slug.title()))
    total = 12
    tint_from = "#F3D98B"
    tint_to = "#B9792A"

    @factory.post_generation
    def members(self, create, extracted, **kwargs):
        if create and extracted:
            self.members.set(extracted)
