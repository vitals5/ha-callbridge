# Setup

## Server

Use HA Core 2026.3 or later with the HTTP, frontend and Companion integrations. The development test version is 2026.12.3. Set a reachable HTTPS address under Settings → System → Network. Configure a second trusted internal HTTPS address for LAN-first access if available. A plain HTTP internal URL is skipped. Use a valid certificate and the root of the host. The client does not accept redirects or custom certificate exceptions.

Follow the HACS installation steps in the README. For a manual installation, extract the versioned CallBridge-HA ZIP into the Home Assistant configuration directory alongside configuration.yaml. It includes custom_components/callbridge and blueprints/automation/callbridge. The separate HACS archive callbridge.zip contains only the contents of custom_components/callbridge. Use one installation method. Restart HA and add the integration once. Open the sidebar as an administrator. The built files are included.

## Pairing and permissions

Use Android 9 or newer. Select the Companion action of the same phone, even if several phones have similar names. The list excludes known non-Android registrations. Verify the selected service using Developer Tools if the device has been renamed. The integration uses the service that supports notification data.

Create a QR code. Scan it in the Android app or open the link from the panel in Companion. For manual entry copy the entire link into the pairing field. Only pair with a server you control. Anyone with the unused link can enroll a phone for five minutes. Never share a screenshot. Revoke stale entries under Devices before pairing a replacement.

Allow notifications, microphone and full-screen calls. CallBridge registers a self-managed calling account automatically. Leave the SIM and default dialer settings unchanged. If registration fails, retry from the app or continue with call notifications. To test the calling account, place a two-way call from Intercom. The Companion wake test checks alert delivery only. Allow Bluetooth for headset routing and battery exemptions if needed. Camera access is used for QR scanning. DND override needs explicit system access and a compatible notification channel. Channel sound settings can be changed in Android.

The app tries the internal address for 1.5 seconds and then uses the external address. The optional setup test requests a real signed wake through Companion. Tap **Close test** and check the wake time. Repeat on Wi-Fi and mobile data. Tap **Finish setup** to use the home screen. The app remembers completion for this pairing. Open Permissions or Connection test on the home screen to revisit setup. The foreground socket remains open while the app is visible. Enable persistent signaling to keep a silent service notification in the background. Reopen the app after reboot.

## Calling and profiles

Choose a phone, all phones or a selection. Allow browser microphone access. Phone users can dial a paired peer from the home screen. To answer an automation as the operator use Join in Intercom. A generic HA camera supplies a preview only. A call has at most two media endpoints.

- `two_way` enables Answer and microphone capture. Optional speech plays locally after the connection starts.
- `one_way_in` reads the message or title on the receiving phone when ringing. This mode does not stream live microphone audio.
- `alert_only` displays an alert with optional buttons. Enable announcement to read a message during ringing.

In Profiles, choose an existing profile or select **New profile**. Enter a title and optional subtitle. The editor generates an ID from the title. Expand Profile ID to change it before the first save. Search for the camera by name or entity ID, then select a result. Clear a selection with ×. Each text field has one value. Existing bilingual values display in the panel language. Editing a caption replaces it with a single value for all phones. Other captions are preserved.

Select **Add button**, give it a label and choose what happens when pressed. Choose **Run script** and select a script by name to start it with script.turn_on. Other presets include scenes, automations, lights, switches and buttons. For additional services, select **Other Home Assistant action**, find the action and optionally choose a target. Expand button options for static JSON data, such as `{"brightness_pct": 40}` for a light. Use the target picker for entity_id. For conditions, templates or several steps, configure an HA script. Use harmless test actions before controlling hardware.

Direct actions are available to every phone receiving the call and run at most once per button per call. Only select trusted recipients. Direct actions also emit the button event. Keep **Send event only** if an existing automation or blueprint performs the same task. The supplied door profile starts in event-only mode.

Use a stock icon such as `mdi:doorbell`, a color, localized captions and up to three buttons. Android uses a small symbol set and falls back to a phone symbol. Use an empty ringtone for the system default, `silent` for vibration only or a readable content://media/ ringtone URI from the receiving phone. Vibration values alternate delay and vibration duration in milliseconds. TTS requires an installed language voice. Use offline voices for local playback.

In Settings select a language, preferred codec, jitter target (60–120 ms), history retention (0–365 days), maximum call duration (default 300 seconds) and concurrent call limit (default three). The newest 500 outcomes fit in the history. Setting retention to zero clears the log. Device sensors retain their most recent values. Revocation terminates active sessions and removes the credential. Device registry cleanup can take one minute.

## Automation contract

Use the device ID shown in Devices. Services require administrator access or a privileged automation context.

| Action | Data |
| --- | --- |
| callbridge.start_call | Required target_device (ID, list or all). Optional profile, title, subtitle, audio_mode, camera_entity, actions, timeout_s (10–120), wake_tier_override (1 or 2), tts_message. Returns call_id on request. |
| callbridge.hangup_call | Exactly one of call_id or target_device |
| callbridge.send_call_update | call_id and any of title, subtitle, camera_entity or actions. Sending the same camera again refreshes the preview. |

Title, subtitle and button label accept a string or an object with en and de. Each button has id and label, optionally icon and hangup. Listen for callbridge_call_started, callbridge_call_ringing, callbridge_call_answered, callbridge_call_declined, callbridge_call_missed and callbridge_call_ended. The callbridge_action_pressed event includes call_id, device_id, action_id and profile. Scope automations to a trusted device, profile and current call. A compromised device or privileged HA user could request an action. Test with a harmless script before connecting physical access controls.

To install a blueprint, import its GitHub file URL under Settings → Automations & scenes → Blueprints. Select the bell sensor, the exact phone ID and the target lock. The supplied automation listens for 30 seconds. On the lock screen, dismiss the keyguard and tap the action again.
