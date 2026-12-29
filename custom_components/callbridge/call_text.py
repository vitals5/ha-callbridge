"""Resolve a call's text once, without evaluating profile text as a template."""

import re
from collections.abc import Mapping
from typing import NamedTuple

from homeassistant.const import STATE_UNKNOWN
from homeassistant.core import State, valid_entity_id
from homeassistant.helpers import trace

from .profiles import BASE_PROFILE

TOKEN = re.compile(r"\{entity_(name|value)\}")


class Detector(NamedTuple):
    name: str
    value: str


def automation_trigger() -> tuple[str | None, State | None]:
    """Read only this run's trigger and preserve the state before any delays."""
    try:
        steps = trace.trace_get(clear=False)
        for path, entries in (steps or {}).items():
            if not entries or path.partition("/")[0] != "trigger":
                continue
            trigger = entries[0].as_dict().get("changed_variables", {}).get("trigger")
            if not isinstance(trigger, Mapping):
                continue
            event = getattr(trigger.get("event"), "data", {})
            state = trigger.get("to_state") or event.get("new_state")
            entity = (
                trigger.get("entity_id")
                or getattr(state, "entity_id", None)
                or event.get("entity_id")
            )
            if isinstance(entity, str) and valid_entity_id(entity):
                if isinstance(state, State) and state.entity_id == entity:
                    return entity, state
                return entity, None
    except AttributeError, IndexError, KeyError, TypeError:
        pass
    return None, None


def detector_text(hass, entity, fallback, fixed, trigger_state):
    if fixed and fallback:
        state = hass.states.get(fallback)
    else:
        state = trigger_state if trigger_state and trigger_state.entity_id == entity else None
        if state is None and entity:
            state = hass.states.get(entity)
        if state is None and fallback:
            state = hass.states.get(fallback)
    if state is None:
        return Detector(str(BASE_PROFILE["title"]), STATE_UNKNOWN)
    return Detector(str(state.name), str(state.state))


def render_call_text(fields, detector):
    """Expand only display text. Never interpret placeholders in a state value."""

    def render(value):
        return TOKEN.sub(
            lambda match: detector.value if match[1] == "value" else detector.name, value
        )[:256]

    for key in ("title", "subtitle", "tts_message"):
        if key in fields:
            value = fields[key]
            if isinstance(value, dict):
                fields[key] = {language: render(text) for language, text in value.items()}
            else:
                fields[key] = render(value)


def display_subtitle(fields):
    """Use speech text for each empty translation without changing the saved subtitle."""
    subtitle = fields["subtitle"]
    speech = fields.get("tts_message", "")

    def display(text):
        return text if text.strip() else speech

    if isinstance(subtitle, dict):
        return {lang: display(text) for lang, text in subtitle.items()}
    return display(subtitle)
