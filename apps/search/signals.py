"""Keep the search index in step with catalogue writes (after the transaction commits)."""

from django.conf import settings
from django.db import transaction
from django.db.models.signals import m2m_changed, post_delete, post_save, pre_delete
from django.dispatch import receiver

from apps.temples.models import ArchitectureStyle, Deity, Region, Temple, TempleGroup

from .indexing import auto_sync_is_suspended
from .tasks import sync_temples_task


def schedule_sync(temple_ids) -> None:
    ids = sorted({str(i) for i in temple_ids})
    if not ids or not settings.ELASTICSEARCH["AUTO_SYNC"] or auto_sync_is_suspended():
        return
    transaction.on_commit(lambda: sync_temples_task.enqueue(ids))


@receiver(post_save, sender=Temple)
@receiver(post_delete, sender=Temple)
def _temple_changed(sender, instance, **kwargs):
    schedule_sync([instance.pk])


@receiver(post_save, sender=Deity)
@receiver(post_save, sender=Region)
@receiver(post_save, sender=ArchitectureStyle)
def _label_changed(sender, instance, created, **kwargs):
    if not created:  # documents embed the labels
        schedule_sync(instance.temples.values_list("pk", flat=True))


@receiver(post_save, sender=TempleGroup)
def _group_saved(sender, instance, created, **kwargs):
    if not created:
        schedule_sync(instance.members.values_list("pk", flat=True))


@receiver(pre_delete, sender=TempleGroup)
def _group_deleted(sender, instance, **kwargs):
    schedule_sync(instance.members.values_list("pk", flat=True))


@receiver(m2m_changed, sender=TempleGroup.members.through)
def _membership_changed(sender, instance, action, reverse, pk_set, **kwargs):
    if action == "pre_clear":
        schedule_sync([instance.pk] if reverse else instance.members.values_list("pk", flat=True))
    elif action in ("post_add", "post_remove"):
        schedule_sync([instance.pk] if reverse else (pk_set or []))
