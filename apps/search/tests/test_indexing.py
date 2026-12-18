from unittest import mock

import pytest
from elastic_transport import ConnectionError as ESConnectionError

from apps.search import indexing
from apps.search.tasks import sync_temples_task

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    client = mock.Mock()
    client.options.return_value = client
    client.indices.exists_alias.return_value = True
    client.indices.get_alias.return_value = {}
    with mock.patch.object(indexing, "get_client", return_value=client):
        yield client


@pytest.fixture
def bulk():
    captured = []

    def fake_bulk(_client, actions):
        captured.extend(actions)
        return len(captured), []

    with mock.patch.object(indexing.helpers, "bulk", side_effect=fake_bulk):
        yield captured


def test_sync_indexes_published_and_removes_the_rest(client, bulk, catalog):
    result = indexing.sync_temples([catalog["kashi"].pk, catalog["hidden"].pk, "4d3c1e7e-0000-0000-0000-000000000000"])
    assert [a["_source"]["slug"] for a in bulk] == ["kashi"]
    assert bulk[0]["_index"] == "test_ourtemples_temples"
    assert result == {"indexed": 1, "removed": 2}
    deleted = {c.kwargs["id"] for c in client.delete.call_args_list}
    assert str(catalog["hidden"].pk) in deleted


def test_sync_creates_index_when_missing(client, bulk, catalog):
    client.indices.exists_alias.return_value = False
    indexing.sync_temples([catalog["kashi"].pk])
    created = client.indices.create.call_args.kwargs
    assert created["index"].startswith("test_ourtemples_temples_")
    assert created["mappings"]["dynamic"] == "strict"
    client.indices.put_alias.assert_called_once()


def test_rebuild_swaps_alias_atomically(client, bulk, catalog):
    client.indices.get_alias.return_value = {"test_ourtemples_temples_old": {}}
    name, count = indexing.rebuild_index()
    assert count == 3
    actions = client.indices.update_aliases.call_args.kwargs["actions"]
    assert actions == [
        {"remove": {"index": "test_ourtemples_temples_old", "alias": "test_ourtemples_temples"}},
        {"add": {"index": name, "alias": "test_ourtemples_temples"}},
    ]
    client.indices.delete.assert_called_once_with(index="test_ourtemples_temples_old")


def test_sync_task_swallows_search_outages(catalog, caplog):
    with mock.patch("apps.search.tasks.sync_temples", side_effect=ESConnectionError("down")):
        sync_temples_task.call([str(catalog["kashi"].pk)])
    assert "Search sync failed" in caplog.text


def _already_exists():
    from elasticsearch import BadRequestError

    meta = mock.Mock(status=400)
    return BadRequestError("resource_already_exists_exception", meta, {"error": {}})


def test_create_conflict_recreates_when_confirmed(client, bulk, catalog):
    client.indices.create.side_effect = [_already_exists(), None]
    asked = []
    name, _ = indexing.rebuild_index(on_conflict=lambda n: asked.append(n) or True)
    assert asked == [name]
    assert client.indices.delete.call_args_list[0] == mock.call(index=name)
    assert client.indices.create.call_count == 2


def test_create_conflict_raises_when_declined(client, bulk, catalog):
    from elasticsearch import BadRequestError

    client.indices.create.side_effect = _already_exists()
    with pytest.raises(BadRequestError):
        indexing.rebuild_index(on_conflict=lambda n: False)
    client.indices.delete.assert_not_called()


def test_command_yes_flag_recreates_without_prompt(client, bulk, catalog):
    from django.core.management import call_command

    client.indices.create.side_effect = [_already_exists(), None]
    with mock.patch("builtins.input") as prompt:
        call_command("search_index", "rebuild", "--yes")
    prompt.assert_not_called()
    assert client.indices.create.call_count == 2


def test_command_prompts_and_aborts_on_no(client, bulk, catalog):
    from django.core.management import CommandError, call_command

    client.indices.create.side_effect = _already_exists()
    with (
        mock.patch("sys.stdin.isatty", return_value=True),
        mock.patch("builtins.input", return_value="n"),
        pytest.raises(CommandError, match="--yes"),
    ):
        call_command("search_index", "rebuild")
    client.indices.delete.assert_not_called()
