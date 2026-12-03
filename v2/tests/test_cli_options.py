"""Guards the custom pytest options. The CI command uses --fuzz-games, so if
the option stops being registered CI must fail here rather than on an
unparseable command line."""


def test_fuzz_games_option_is_registered(fuzz_games):
    assert isinstance(fuzz_games, int) and fuzz_games > 0
