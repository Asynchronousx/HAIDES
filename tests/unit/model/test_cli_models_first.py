"""What the table `[models]` of a CLI's file asks for where a line gives a session its model before it is opened
(`model/cli_models`, `model/cli_models_set`): each thing that is missing, or stands beside what it cannot stand beside.
"""
from pathlib import Path                                                     # a file of the tests

import pytest                                                                # one case for each

from ade.model.cli_description import DescriptionError, parse                # under test

FIRST = (Path(__file__).parents[2] / "programs" / "opener.toml").read_text(encoding="utf-8")  # a session is made first


@pytest.mark.parametrize("old, new, key, why", [
    ('list = ["models"]\nread = "table"\n', "", "models.", "is missing"),
    ('group = "provider"\n', "", "models.group", "tells the provider"),
    ("setup = ", 'model = ["-m", "{model}"]\nsetup = ', "models.model", "no meaning beside `before`"),
    ('{"id":"{id}","model":"{bare}"', '{"id":"{id}","model":"x"', "models.before", "does not hold {id} and {model}"),
    ('"effort":"{effort}"', '"effort":"x"', "models.before_effort", "{effort}"),
    ('["has", "{folder}"]', '["has", "{id}"]', "models.ready", "{id}"),
    ('id = "{provider}/{model}"\n', "", "models.id", "is missing"),
    ('id = "{provider}/{model}"', 'id = "model"', "models.id", "made of columns"),
    ("setup = ", 'efforts = ["low"]\nsetup = ', "models.thinks", "is missing"),
    ("setup = ", "forgets = true\nsetup = ", "models.forgets", "needs `model`"),
    ('file = "settings.json"', 'file = "settings.yaml"', "models.set.file", ""),
    ('file = "settings.json"', 'file = "../settings.json"', "models.set.file", ""),
    ('file = "settings.json"', 'file = "settings.json"\nlist = ["config"]', "models.set.", ""),
])
def test_what_a_model_given_first_needs(old, new, key, why):
    """Each refused by its key, in words."""
    # Catches: a file taken as good, whose sessions then start with a model nobody chose.
    assert parse(FIRST, "opener").models.before and old in FIRST
    with pytest.raises(DescriptionError) as error:
        parse(FIRST.replace(old, new, 1), "opener")
    assert error.value.key.startswith(key) and why in str(error.value), str(error.value)
