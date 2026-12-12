from jeuxRPG.multiplayer import (
    faction_relations,
    narrative_catalog,
    reputation,
    world_news,
)


def test_normalisation_contracts_have_explicit_positive_versions():
    assert narrative_catalog.CATALOGUE_VERSION == 1
    assert faction_relations.POLICY_VERSION == 1
    assert reputation.POLICY_VERSION == 1
    assert world_news.EVENT_FORMAT_VERSION == 1
