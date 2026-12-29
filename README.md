<picture>
  <source media="(prefers-color-scheme: dark)" srcset="custom_components/callbridge/brand/dark_logo.png">
  <img alt="CallBridge" src="custom_components/callbridge/brand/logo.png" width="370">
</picture>

[![CI](https://github.com/vitals5/ha-callbridge/actions/workflows/ci.yml/badge.svg)](https://github.com/vitals5/ha-callbridge/actions/workflows/ci.yml)

Ring one phone or a group from Home Assistant. Answer on Android, use the browser as an intercom or talk between two paired phones. The first phone to answer stops the other phones ringing. Profile buttons can run scripts and other actions or send events to Home Assistant.

**Early release.** Device testing is still required. Do not rely on CallBridge for emergency calls or safety-critical alarms.

- Native Android app with a self-managed calling account, call notifications, optional continuous signaling, live camera images, camera talkback and local speech synthesis.
- Locally served admin panel for calling, pairing, profiles, history, diagnostics and settings. English and German interfaces.
- Opus or PCM16LE over the existing Home Assistant HTTPS endpoint. No separate media host, UDP port, STUN, TURN or third-party notification subscription is needed.
- The default wake path uses your existing Android Companion notification channel, which may depend on Google push. Continuous signaling can operate over the HA connection alone. HA and any TLS-terminating proxy can see relayed audio.

## Install

1. Install the Android Home Assistant Companion app and register the phone with HA. Confirm that its notification action works.
2. Add `https://github.com/vitals5/ha-callbridge` to HACS as a custom **Integration** repository. Download CallBridge, restart HA and add **CallBridge** in Settings → Devices & services.
3. Install the signed APK from [Releases](https://github.com/vitals5/ha-callbridge/releases). Open **CallBridge → Devices** in HA, select the phone's Companion service and create a pairing code.
4. Scan the code in CallBridge, check the HTTPS origin, connect and finish the permission checks. Run the optional Companion test, choose **Finish setup**, then call the phone from **Intercom**.

For manual installation use the **CallBridge-HA** ZIP from [the latest release](https://github.com/vitals5/ha-callbridge/releases/latest). Extract it into your Home Assistant configuration directory. It includes the custom component and automation blueprints. HACS uses the smaller flat `callbridge.zip` instead.

See [setup](docs/setup.md), [tunnel configuration](docs/cloudflared.md), [troubleshooting](docs/troubleshooting.md) and the [device test matrix](docs/testing.md).

## Start a call

In Home Assistant choose **CallBridge → Start a call**, then select a device and profile by name. Profiles support one primary camera with talkback and up to four additional video feeds. Use **+ Detector name** in a profile to [show and announce the triggering entity](docs/setup.md#detector-names-in-calls). Advanced overrides remain available in YAML.

```yaml
action: callbridge.start_call
data:
  target_device: all
  profile: door
  timeout_s: 30
  camera_entity: camera.entrance
response_variable: started
```

A camera profile now sends speech to the selected camera after answer. The camera needs a working two-way WebRTC provider in HA. Choose Browser as the audio peer for the previous operator workflow. Omit the camera field if unavailable. An administrator can join browser-mode automation calls from Intercom. The built-in door profile emits an unlock request. It has no direct access to a lock. Review the [English](blueprints/automation/callbridge/door_en.yaml) or [German](blueprints/automation/callbridge/door_de.yaml) blueprint before enabling an automation.

## Development

[Architecture](docs/architecture.md) · [Wire protocol](docs/protocol.md) · [Build and verification](docs/testing.md)

Original code is distributed under the [MIT license](LICENSE). See the [bundled library notices](frontend/public/NOTICE.txt) and [native audio license](android/app/src/main/assets/opus-license.txt).
