"""Resolve a call's detector once, without evaluating profile text as a template."""

from collections.abc import Mapping

from homeassistant.core import valid_entity_id
from homeassistant.helpers import trace

from .profiles import BASE_PROFILE

NAME = "{entity_name}"


def automation_entity() -> str | None:
    """Read only the trigger of this automation run. Never search stored traces."""
    # The service context does not carry trigger variables. Some HA versions
    # and nested scripts do not expose a trigger step. Explicit input wins.
    try:
        steps = trace.trace_get(clear=False)
        if not steps:
            return None
        for path, entries in steps.items():
            if not entries or path.partition("/")[0] != "trigger":
                continue
            trigger = entries[0].as_dict().get("changed_variables", {}).get("trigger")
            if not isinstance(trigger, Mapping):
                continue
            event = getattr(trigger.get("event"), "data", {})
            entity = (
                trigger.get("entity_id")
                or getattr(trigger.get("to_state"), "entity_id", None)
                or event.get("entity_id")
            )
            if isinstance(entity, str) and valid_entity_id(entity):
                return entity
    except AttributeError, IndexError, KeyError, TypeError:
        return None
    return None


def detector_name(hass, entity, fallback):
    for candidate in (entity, fallback):
        if candidate and (state := hass.states.get(candidate)) is not None:
            return str(state.name)
    return BASE_PROFILE["title"]


def render_call_text(fields, name):
    """Expand only display text. Leave button IDs, actions and saved profiles intact."""

    def render(value):
        return value.replace(NAME, name)[:256]

    for key in ("title", "subtitle", "tts_message"):
        if key in fields:
            value = fields[key]
            if isinstance(value, dict):
                fields[key] = {language: render(text) for language, text in value.items()}
            else:
                fields[key] = render(value)
