from unittest import mock

import pytest

from apps.search.indexing import auto_sync_suspended
from apps.temples.tests.factories import DeityFactory, TempleFactory, TempleGroupFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def enqueue(settings):
    settings.ELASTICSEARCH = {**settings.ELASTICSEARCH, "AUTO_SYNC": True}
    with mock.patch("apps.search.signals.sync_temples_task") as task:
        yield task.enqueue


def synced_ids(enqueue) -> set[str]:
    return {i for call in enqueue.call_args_list for i in call.args[0]}


def test_temple_save_syncs_after_commit(enqueue, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        temple = TempleFactory()
    enqueue.assert_not_called()  # nothing until the transaction commits
    for callback in callbacks:
        callback()
    assert str(temple.pk) in synced_ids(enqueue)


def test_deleting_a_temple_syncs_its_id(enqueue, django_capture_on_commit_callbacks):
    temple = TempleFactory()
    pk = str(temple.pk)
    with django_capture_on_commit_callbacks(execute=True):
        temple.delete()
    assert enqueue.call_args.args[0] == [pk]


def test_label_change_resyncs_its_temples(enqueue, django_capture_on_commit_callbacks):
    deity = DeityFactory(code="Surya")
    temple = TempleFactory(deity=deity)
    enqueue.reset_mock()
    with django_capture_on_commit_callbacks(execute=True):
        deity.label = {"en": "Surya", "hi": "सूर्य देव"}
        deity.save()
    assert synced_ids(enqueue) == {str(temple.pk)}


def test_group_membership_change_resyncs_members(enqueue, django_capture_on_commit_callbacks):
    temple = TempleFactory()
    group = TempleGroupFactory()
    enqueue.reset_mock()
    with django_capture_on_commit_callbacks(execute=True):
        group.members.add(temple)
    assert synced_ids(enqueue) == {str(temple.pk)}


def test_suspended_sync_enqueues_nothing(enqueue, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True), auto_sync_suspended():
        TempleFactory()
    enqueue.assert_not_called()


def test_auto_sync_disabled_by_setting(settings, django_capture_on_commit_callbacks):
    with mock.patch("apps.search.signals.sync_temples_task") as task, django_capture_on_commit_callbacks(execute=True):
        TempleFactory()
    task.enqueue.assert_not_called()
