## Entity values and speech on the call screen

- **+ Entity value** inserts `{entity_value}` in a profile's title, subtitle or speech text. To switch an existing profile, select `{entity_name}` before pressing the button. Saved name placeholders keep their previous meaning.
- State triggers use the value captured at the time of the trigger when available. To read a text helper instead, select it as the fallback entity and enable **Always use this entity**. A binary sensor usually returns `on` or `off`.
- Leave the subtitle blank to display speech text on Android and in the Home Assistant call panel. A custom subtitle still takes priority. Speech text may be visible on the lock screen.

For Marketplace installations, update CallBridge under **Settings → Updates**. For manual installations, extract `CallBridge-HA-v0.1.8.zip` into your configuration directory. Restart Home Assistant and reload the panel. No Android update or new pairing is required. See [setup and examples](https://github.com/vitals5/ha-callbridge/blob/v0.1.8/docs/setup.md#entity-values-in-calls).
