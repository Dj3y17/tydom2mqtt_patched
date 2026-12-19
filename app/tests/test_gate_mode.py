import json

import pytest

import tydom.MessageHandler as message_handler_module
from tydom.MessageHandler import MessageHandler

DEVICE_ID = 1772202554
ENDPOINT_ID = 1772202554
ENTITY_ID = f"{DEVICE_ID}_{ENDPOINT_ID}"
UNIQUE_ID = f"{ENDPOINT_ID}_{DEVICE_ID}"

GATE_ENDPOINT = {
    "id": ENDPOINT_ID,
    "error": 0,
    "data": [
        {"name": "level", "validity": "upToDate", "value": 0},
        {"name": "thermicDefect", "validity": "upToDate", "value": False},
    ],
}


class FakePublisher:
    def __init__(self):
        self.messages = {}

    def publish(self, topic, payload, qos=0, retain=False):
        self.messages[topic] = payload


class FakeMqtt:
    def __init__(self):
        self.mqtt_client = FakePublisher()


class FakeTydomClient:
    cmd_prefix = ""


@pytest.fixture(autouse=True)
def gate_device(monkeypatch):
    monkeypatch.setitem(message_handler_module.device_name, UNIQUE_ID, "Portail")
    monkeypatch.setitem(message_handler_module.device_type, UNIQUE_ID, "gate")
    message_handler_module.gate_discovery_cleaned.clear()


async def _parse(gate_mode):
    mqtt = FakeMqtt()
    handler = MessageHandler(
        incoming_bytes=b"",
        tydom_client=FakeTydomClient(),
        mqtt_client=mqtt,
        gate_mode=gate_mode,
    )
    await handler.parse_endpoint_data(GATE_ENDPOINT, DEVICE_ID)
    return mqtt.mqtt_client.messages


def _run(coro):
    import asyncio

    return asyncio.run(coro)


def test_switch_mode_exposes_the_gate_as_a_switch():
    messages = _run(_parse("switch"))

    config = json.loads(messages[f"homeassistant/switch/tydom/{ENTITY_ID}/config"])
    assert config["command_topic"] == f"switch/tydom/{ENTITY_ID}/set_levelCmdGate"
    assert messages[f"switch/tydom/{ENTITY_ID}/state"] == "OFF"
    # The cover left by the other mode is removed
    assert messages[f"homeassistant/cover/tydom/{ENTITY_ID}/config"] is None


def test_cover_mode_exposes_the_gate_as_a_gate_cover():
    messages = _run(_parse("cover"))

    config = json.loads(messages[f"homeassistant/cover/tydom/{ENTITY_ID}/config"])
    assert config["device_class"] == "gate"
    assert config["command_topic"] == f"cover/tydom/{ENTITY_ID}/set_garageLevelCmd"
    assert f"switch/tydom/{ENTITY_ID}/state" not in messages
    # The switch left by the other mode is removed
    assert messages[f"homeassistant/switch/tydom/{ENTITY_ID}/config"] is None


def test_stale_discovery_is_removed_only_once_per_gate():
    _run(_parse("switch"))
    messages = _run(_parse("switch"))

    assert f"homeassistant/cover/tydom/{ENTITY_ID}/config" not in messages


def test_default_mode_is_switch():
    handler = MessageHandler(
        incoming_bytes=b"", tydom_client=FakeTydomClient(), mqtt_client=None
    )
    assert handler.gate_mode == "switch"


def test_unsupported_device_in_configuration_is_logged(caplog):
    config = {
        "endpoints": [
            {
                "id_endpoint": 42,
                "id_device": 43,
                "name": "Mystery",
                "first_usage": "foo",
                "last_usage": "bar",
            }
        ]
    }
    with caplog.at_level("WARNING"):
        _run(MessageHandler.parse_config_data(config))

    assert "name=Mystery, first_usage=foo, last_usage=bar" in caplog.text
    assert "42_43" not in message_handler_module.device_type


@pytest.mark.parametrize("last_usage", ["gate", "gate_horizontal"])
def test_gate_usages_are_mapped_to_gate(last_usage):
    config = {
        "endpoints": [
            {
                "id_endpoint": 7,
                "id_device": 8,
                "name": "_Portail 1",
                "first_usage": "gate",
                "last_usage": last_usage,
            }
        ]
    }
    _run(MessageHandler.parse_config_data(config))

    assert message_handler_module.device_type["7_8"] == "gate"
    assert message_handler_module.device_name["7_8"] == "_Portail 1"
