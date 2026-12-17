import importlib.metadata

import use_notify


def test_version_matches_installed_metadata():
    assert use_notify.__version__ == importlib.metadata.version("use-notify")
