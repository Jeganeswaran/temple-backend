from apps.search.queries import SortOrder, TempleSearchParams, build_search_request, build_suggest_request


def test_match_all_with_published_filter_by_default():
    body = build_search_request(TempleSearchParams())
    assert body["query"]["bool"]["must"] == [{"match_all": {}}]
    assert body["query"]["bool"]["filter"] == [{"term": {"is_published": True}}]
    assert body["sort"] == [{"sort_order": "asc"}]
    assert (body["from_"], body["size"], body["source"]) == (0, 20, False)


def test_text_query_is_fuzzy_and_prefix_aware():
    should = build_search_request(TempleSearchParams(query="tirupati"))["query"]["bool"]["must"][0]["bool"]["should"]
    full, prefix = should
    assert full["multi_match"]["fuzziness"] == "AUTO"
    assert "name.hi^4" in full["multi_match"]["fields"] and "deity_label.ta^2" in full["multi_match"]["fields"]
    assert prefix["multi_match"]["type"] == "bool_prefix"


def test_filters_and_geo_radius():
    params = TempleSearchParams(deity="Shiva", region="south", group="jyotirlinga", lat=13.0, lng=80.0, radius_km=50)
    filters = build_search_request(params)["query"]["bool"]["filter"]
    assert {"term": {"deity": "Shiva"}} in filters
    assert {"term": {"groups": "jyotirlinga"}} in filters
    assert {"geo_distance": {"distance": "50km", "point": {"lat": 13.0, "lon": 80.0}}} in filters


def test_default_sort_is_distance_when_point_without_text():
    params = TempleSearchParams(lat=13.0, lng=80.0)
    assert params.effective_sort == SortOrder.DISTANCE
    assert "_geo_distance" in build_search_request(params)["sort"][0]
    assert TempleSearchParams(query="x", lat=1, lng=1).effective_sort == SortOrder.RELEVANCE


def test_relevance_sort_and_paging():
    body = build_search_request(TempleSearchParams(query="shiva", page=3, page_size=10))
    assert body["sort"][0] == "_score"
    assert body["from_"] == 20


def test_name_sort():
    assert build_search_request(TempleSearchParams(sort=SortOrder.NAME))["sort"] == [{"name.en.sort": "asc"}]


def test_suggest_request():
    body = build_suggest_request("tiru", 5)
    assert body["size"] == 5 and body["source"] == ["slug", "name"]
    assert body["query"]["bool"]["filter"] == [{"term": {"is_published": True}}]
