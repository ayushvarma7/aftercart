from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from tme.config import config_dir, load_world
from tme.config_schema import ConfigError


@pytest.fixture()
def cfg(tmp_path: Path) -> Path:
    shutil.copytree(config_dir(), tmp_path / "config")
    return tmp_path / "config"


def edit(path: Path, old: str, new: str) -> None:
    s = path.read_text()
    assert old in s
    path.write_text(s.replace(old, new, 1))


def test_shipped_config_is_valid() -> None:
    assert load_world().offers


def test_negative_payout_names_file_offer_and_field(cfg: Path) -> None:
    edit(cfg / "offers.yaml", "payout: 12.0", "payout: -1")
    with pytest.raises(ConfigError, match=r"offers.yaml: offer 'park_venue': payout"):
        load_world(cfg)


def test_unknown_field_is_a_typo_not_ignored(cfg: Path) -> None:
    edit(cfg / "offers.yaml", "payout: 12.0", "payoutt: 12.0, payout: 12.0")
    with pytest.raises(ConfigError, match="payoutt"):
        load_world(cfg)


def test_unknown_advertiser(cfg: Path) -> None:
    edit(cfg / "offers.yaml", "advertiser: parkright", "advertiser: nobody")
    with pytest.raises(ConfigError, match="unknown advertiser 'nobody'"):
        load_world(cfg)


def test_bad_yaml_and_missing_file(cfg: Path) -> None:
    (cfg / "flags.yaml").write_text("a: [unclosed\n")
    with pytest.raises(ConfigError, match="flags.yaml: invalid YAML"):
        load_world(cfg)
    (cfg / "flags.yaml").unlink()
    with pytest.raises(ConfigError, match="flags.yaml: file not found"):
        load_world(cfg)


def test_default_policy_must_exist(cfg: Path) -> None:
    edit(cfg / "policies.yaml", "default_policy: lin_ts", "default_policy: nope")
    with pytest.raises(ConfigError, match="default_policy 'nope'"):
        load_world(cfg)
