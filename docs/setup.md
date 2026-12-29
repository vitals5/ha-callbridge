# Setup

## Server

Use HA Core 2026.3 or later with the HTTP, frontend and Companion integrations. The development test version is 2026.12.3. Set a reachable HTTPS address under Settings → System → Network. Configure a second trusted internal HTTPS address for LAN-first access if available. A plain HTTP internal URL is skipped. Use a valid certificate and the root of the host. The client does not accept redirects or custom certificate exceptions.

On Home Assistant 2026.11 or later, follow the [Marketplace installation steps](../README.md#home-assistant-marketplace). For a manual installation, extract the versioned CallBridge-HA ZIP into the Home Assistant configuration directory alongside `configuration.yaml`. It includes `custom_components/callbridge` and `blueprints/automation/callbridge`. The separate Marketplace archive `callbridge.zip` contains only the contents of custom_components/callbridge. Use one installation method. Restart HA and add the integration once. Open the sidebar as an administrator. The built files are included.

## Pairing and permissions

Use Android 9 or newer. Select the Companion action of the same phone, even if several phones have similar names. The list excludes known non-Android registrations. Verify the selected service using Developer Tools if the device has been renamed. The integration uses the service that supports notification data.

Create a QR code. Scan it in the Android app or open the link from the panel in Companion. For manual entry copy the entire link into the pairing field. Only pair with a server you control. Anyone with the unused link can enroll a phone for five minutes. Never share a screenshot. Revoke stale entries under Devices before pairing a replacement.

Allow notifications, microphone and full-screen calls. CallBridge registers a self-managed calling account automatically. Leave the SIM and default dialer settings unchanged. If registration fails, retry from the app or continue with call notifications. To test the calling account, place a two-way call from Intercom. The Companion wake test checks alert delivery only. Allow Bluetooth for headset routing and battery exemptions if needed. Camera access is used for QR scanning. DND override needs explicit system access and a compatible notification channel. Channel sound settings can be changed in Android.

The app tries the internal address for 1.5 seconds and then uses the external address. The optional setup test requests a real signed wake through Companion. Tap **Close test** and check the wake time. Repeat on Wi-Fi and mobile data. Tap **Finish setup** to use the home screen. The app remembers completion for this pairing. Open Permissions or Connection test on the home screen to revisit setup. The foreground socket remains open while the app is visible. Enable persistent signaling to keep a silent service notification in the background. Reopen the app after reboot.

## Calling and profiles

Choose a phone, all phones or a selection. Allow browser microphone access. Phone users can dial a paired peer from the home screen. To answer an automation as the operator use Join in Intercom. When a camera is selected, two-way calls use its audio by default. Choose **Browser** under **Talk to** to keep a camera preview with browser audio. A call has at most two media endpoints.

- `two_way` enables Answer and microphone capture. Optional speech plays locally after the connection starts.
- `one_way_in` reads the message or title on the receiving phone when ringing. This mode does not stream live microphone audio.
- `alert_only` displays an alert with optional buttons. Enable announcement to read a message during ringing.

In Profiles, choose an existing profile or select **New profile**. Enter a title and optional subtitle. The editor generates an ID from the title. Expand Profile ID to change it before the first save. Search for the camera by name or entity ID, then select a result. Clear a selection with ×. Each text field has one value. Existing bilingual values display in the panel language. Editing a caption replaces it with a single value for all phones. Other captions are preserved.

Select **Add button**, give it a label and choose what happens when pressed. Choose **Run script** and select a script by name to start it with script.turn_on. Other presets include scenes, automations, lights, switches and buttons. For additional services, select **Other Home Assistant action**, find the action and optionally choose a target. Expand button options for static JSON data, such as `{"brightness_pct": 40}` for a light. Use the target picker for entity_id. For conditions, templates or several steps, configure an HA script. Use harmless test actions before controlling hardware.

Direct actions are available to every phone receiving the call and run at most once per button per call. Only select trusted recipients. Direct actions also emit the button event. Keep **Send event only** if an existing automation or blueprint performs the same task. The supplied door profile starts in event-only mode.

Search profile and button icons by name or MDI ID. The Android app includes the panel icon set for offline use. A button without an icon shows its label only. Clear an existing choice with × to search again. Select the phone ringtone, notification sound, alarm, no ringtone or **Selected on phone**. For the last option, use **Choose ringtone** on the Android home screen. The sound selection stays on that phone. Existing media URIs continue to work. Android notification settings can override a channel.

Automatic audio output uses the speaker for camera calls and announcements and the earpiece for other calls. Set an explicit earpiece, speaker or headset preference per profile. Tap the current output to change it during a call. Choose a vibration preset or enter alternating buzz and pause lengths in milliseconds. For example, `300, 180, 300, 1100` gives two pulses and a longer pause before repeating. A single duration creates a pulse followed by a one-second pause. A leading zero from an older pattern is accepted. Choose **Off** to disable vibration. Check the phone sound mode, vibration intensity and interruption settings. TTS requires an installed language voice. Use offline voices for local playback.

In Settings select a language, preferred codec, jitter target (60–120 ms), history retention (0–365 days), maximum call duration (default 300 seconds) and concurrent call limit (default three). The newest 500 outcomes fit in the history. The Android home screen requests the ten most recent calls for that phone. New entries include the call title, direction, time and result. Wake tests are excluded. Setting retention to zero clears the log. Device sensors retain their most recent values. Revocation terminates active sessions and removes the credential. Device registry cleanup can take one minute.

### Entity values in calls

In **Profiles**, press **+ Entity value** next to **Title**, **Subtitle** or **Speech text**. This inserts `{entity_value}` at the cursor. To update a profile from v0.1.7, select the old `{entity_name}` placeholder before pressing the button. Existing name placeholders still use the display name.

For example, set the title to `Alarm`, leave the subtitle empty and enter `Please check {entity_value}.` as the speech text. When the entity named Last detector has the state `Kitchen smoke detector`, the phone and live panel show “Please check Kitchen smoke detector.” under the title. Entering a subtitle overrides this display without changing speech. For immediate playback choose **Spoken message** or enable **Read aloud when ringing**. An empty speech field uses the title when ringing.

The value is the raw Home Assistant state. A binary sensor typically reports `on` or `off`. For a readable message, select a text helper under **Fallback entity** and enable **Always use this entity**. This reads the selected entity at call start, even if a different device triggered the automation. The preview uses the selected entity or an example. Choose values suitable for the lock screen. Titles can also appear in call history.

With the fixed source disabled, CallBridge uses the current automation's triggering entity when available. It keeps the state from the trigger even if it changes before the call starts. If only an entity ID is available, CallBridge reads the current state at call start. Later text updates reuse the same value. Manual calls and triggers without an entity use the optional fallback. A missing source yields `unknown` for the value and CallBridge for the name. Test by changing a test entity's state. Running the actions manually skips the trigger.

An explicit `trigger_entity` overrides automatic trigger detection. Use it if the automation does not expose a trigger to CallBridge, or pass the ID through as a variable when calling a script. This example assumes a state trigger and a saved profile with ID `alarm`.

```yaml
actions:
  - action: callbridge.start_call
    data:
      target_device: all
      profile: alarm
      trigger_entity: "{{ trigger.entity_id }}"
```

Home Assistant renders the YAML template. Profile fields support the literal `{entity_value}` and `{entity_name}` placeholders. Each expanded text is limited to 256 characters. Button actions and service data are unaffected.

## Camera calls

Choose a camera with working talkback in HA, select **Two-way audio** and leave **Talk to** set to **Camera**. Accept the call and grant microphone access. Talk normally without holding a button. The camera connection status distinguishes a negotiated duplex stream, listen-only audio and unavailable audio. Negotiation cannot confirm the physical speaker volume. Check HA preview settings and camera-specific audio settings. Providers limited to snapshots or a one-way stream cannot supply a microphone return path. On such cameras choose **Browser** if an operator is available.

Select up to four additional camera entities by name after the first camera. The list order determines display order. To change the microphone destination select a new primary camera before calling. Additional feeds use video-only sessions while a call is active. Cameras without live WebRTC use periodic snapshots where available. Each additional stream consumes HA decoding resources and network bandwidth.

For [Reolink](https://www.home-assistant.io/integrations/reolink/#two-way-audio) use a live stream such as Fluent, select the RTSP protocol in the integration and enable the two-way audio preview under Settings → System → Labs where required. Test both directions in the HA live view over HTTPS. The camera name alone cannot confirm support.

## Automation contract

Choose **CallBridge → Start a call** in the HA action editor, then select a phone and a profile. Edit the profile to change call behavior. End a call by device or update the title, subtitle or ringing camera by device. Reload the editor if a new pairing or profile is missing. In YAML use the device ID shown in Devices. Services require administrator access or a privileged automation context.

| Action | Data |
| --- | --- |
| callbridge.start_call | Required target_device (ID, list or all). Optional profile, trigger_entity, title, subtitle, audio_mode, camera_entity, extra_cameras (list of up to four), audio_peer (camera or panel), output (auto, speaker, earpiece or headset), actions, timeout_s (10–120), wake_tier_override (1 or 2), tts_message. Returns call_id on request. |
| callbridge.hangup_call | Exactly one of call_id or target_device |
| callbridge.send_call_update | Either call_id or target_device and any of title, subtitle, camera_entity or actions. The camera can only be changed before answer. |

Title, subtitle and button label accept a string or an object with en and de. Each button has id and label, optionally icon and hangup. Listen for callbridge_call_started, callbridge_call_ringing, callbridge_call_answered, callbridge_call_declined, callbridge_call_missed and callbridge_call_ended. The callbridge_action_pressed event includes call_id, device_id, action_id and profile. Scope automations to a trusted device, profile and current call. A compromised device or privileged HA user could request an action. Test with a harmless script before connecting physical access controls.

To install a blueprint, import its GitHub file URL under Settings → Automations & scenes → Blueprints. Select the bell sensor, the exact phone ID and the target lock. The supplied automation listens for 30 seconds. When pressing a button on a locked phone, complete the unlock prompt. The request continues only if the same call is still present. A confirmation means HA accepted the service request. Check script traces for later failures.
