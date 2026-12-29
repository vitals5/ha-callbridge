## Detector names in calls

- Insert `{entity_name}` into the title, subtitle or speech text with **+ Detector name** in Profiles. The editor previews the message as you type.
- Use one profile for multiple detectors. CallBridge uses the triggering entity's display name when the current automation provides one. The live panel and Android phone receive the same resolved text.
- Choose a fallback entity for manual calls and triggers without an entity. If neither name is available, the placeholder becomes CallBridge. Automations and scripts can also pass `trigger_entity` explicitly.
- Choose **Spoken message** or **Read aloud when ringing** for immediate speech. See [setup and examples](https://github.com/vitals5/ha-callbridge/blob/v0.1.7/docs/setup.md#detector-names-in-calls).

Update the integration in HACS or extract `CallBridge-HA-v0.1.7.zip` into the Home Assistant configuration directory. Restart Home Assistant and reload the panel. Android v0.1.6 already supports these messages. No new pairing is required.
