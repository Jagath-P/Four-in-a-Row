import pytest

from v2.core.config import PRESETS, QUICK, STANDARD, GameConfig


def test_presets_are_valid():
    assert STANDARD.N == 8 and STANDARD.K == 5 and STANDARD.P == 10
    assert QUICK.S == 1
    for name, c in PRESETS.items():
        assert 0.2 < c.occupancy < 0.45, f"{name} occupancy {c.occupancy:.0%}"


@pytest.mark.parametrize("kwargs", [
    dict(N=5), dict(N=11), dict(K=3), dict(K=7), dict(P=6), dict(P=9),
    dict(S=0), dict(S=6), dict(M=0), dict(N=6, P=20),
])
def test_invalid_configs_raise(kwargs):
    with pytest.raises(ValueError):
        GameConfig(**kwargs)


def test_round_trip():
    for c in PRESETS.values():
        assert GameConfig.from_dict(c.to_dict()) == c
