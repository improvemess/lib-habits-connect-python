from importlib.metadata import version

import improvemess_habits


def test_version_matches_metadata() -> None:
    assert improvemess_habits.__version__ == version("improvemess-habits")
