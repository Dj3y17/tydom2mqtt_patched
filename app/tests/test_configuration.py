import json

import pytest

import configuration.Configuration as configuration_module
from configuration.Configuration import Configuration


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("TYDOM_MAC", "001A25AABBCC")
    monkeypatch.setenv("TYDOM_PASSWORD", "secret")
    monkeypatch.delenv("TYDOM_GATE_MODE", raising=False)
    return monkeypatch


def test_gate_mode_defaults_to_switch(env):
    configuration = Configuration()
    configuration.validate()
    assert configuration.tydom_gate_mode == "switch"


@pytest.mark.parametrize("value", ["cover", "COVER", " Cover "])
def test_gate_mode_from_environment_is_normalized(env, value):
    env.setenv("TYDOM_GATE_MODE", value)
    configuration = Configuration()
    configuration.validate()
    assert configuration.tydom_gate_mode == "cover"


def test_invalid_gate_mode_stops_the_application(env):
    env.setenv("TYDOM_GATE_MODE", "garage")
    configuration = Configuration()
    with pytest.raises(SystemExit):
        configuration.validate()


def test_gate_mode_from_hassio_options(env, tmp_path):
    options = tmp_path / "options.json"
    options.write_text(json.dumps({"TYDOM_GATE_MODE": "cover"}))

    real_open = open

    def fake_open(path, *args, **kwargs):
        if path == "/data/options.json":
            return real_open(options, *args, **kwargs)
        return real_open(path, *args, **kwargs)

    env.setattr(configuration_module, "open", fake_open, raising=False)
    configuration = Configuration()
    configuration.override_configuration_for_hassio()
    configuration.validate()
    assert configuration.tydom_gate_mode == "cover"
