from skyalerts.api.admin import _state
from skyalerts.editable import editable_defaults


def test_state_labels_every_default_key():
    labels = _state({})["labels"]
    for key in editable_defaults():
        assert isinstance(labels[key]["section"], str)
        assert isinstance(labels[key]["label"], str)
        assert isinstance(labels[key]["order"], list)


def test_state_labels_cover_leftover_overrides_in_other():
    labels = _state({"old.renamed.key": 1})["labels"]
    assert labels["old.renamed.key"]["section"] == "Other"
    assert labels["old.renamed.key"]["label"] == "old.renamed.key"
