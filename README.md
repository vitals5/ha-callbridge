<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="custom_components/callbridge/brand/dark_logo.png">
    <img alt="CallBridge" src="custom_components/callbridge/brand/logo.png" width="370">
  </picture>
</p>

<p align="center">
  <a href="https://github.com/vitals5/ha-callbridge/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/vitals5/ha-callbridge/actions/workflows/ci.yml/badge.svg"></a>
  <a href="https://github.com/vitals5/ha-callbridge/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/vitals5/ha-callbridge"></a>
</p>

Turn a Home Assistant automation into an incoming Android call. When someone rings the doorbell, see who is there, talk through a supported camera and run a Home Assistant action without leaving the call.

[Install CallBridge](#install-callbridge) · [Download the Android app](https://github.com/vitals5/ha-callbridge/releases/latest) · [Set up a doorbell call](#set-up-a-doorbell-call) · [Troubleshooting](docs/troubleshooting.md)

<p align="center">
  <img src="docs/images/android-doorbell-call.png" width="295" alt="CallBridge on Android during a doorbell call. Two action buttons sit above the main camera, with mute, speaker and hang-up controls above a second view.">
  <br>
  <em>Android call screen in German. Both camera views are blurred for privacy.</em>
</p>

## What you can do

- **Ring one phone or a group.** When someone answers, the other phones stop ringing. Use the browser intercom or talk between two paired phones.
- **See up to five cameras.** The primary camera handles two-way audio when supported. The other four views are video only.
- **Run actions during a call.** Add up to three buttons to a profile. Each can start a script, call a Home Assistant action or send an event to an automation.
- **Show and speak an entity value.** Insert `{entity_value}` in a title, subtitle or speech message. Leave the subtitle blank to show the speech text on the call screen. [Choose a value source](docs/setup.md#entity-values-in-calls).
- **Manage calls in Home Assistant.** Pair phones, edit profiles, review recent calls and download diagnostics. The panel and Android app support English and German.

**Early release.** Test your devices and network before relying on notifications. Do not use CallBridge for emergency calls or safety-critical alarms.

## Install CallBridge

You need Home Assistant Core 2026.3 or later, a reachable HTTPS address and an Android 9 or newer phone registered in the Home Assistant Companion app. Confirm that the phone can receive a Companion notification.

### Home Assistant Marketplace

[![Open CallBridge in Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=vitals5&repository=ha-callbridge&category=integration)

On Home Assistant 2026.11 or later, use the button above or follow these steps as an administrator.

1. Open **Settings → Marketplace → Add from link**.
2. Enter `https://github.com/vitals5/ha-callbridge` and select **Add**. Connect GitHub if prompted.
3. Open **CallBridge**, select **Install** and confirm the version.
4. Complete setup when prompted. If required, restart Home Assistant. To start setup later, open **Settings → Devices & services → Add integration** and search for **CallBridge**.

Future integration updates appear under **Settings → Updates**. See the [Marketplace guide](https://www.home-assistant.io/integrations/marketplace/) for details.

### Manual installation

For earlier Home Assistant versions or manual installs, download `CallBridge-HA-vX.Y.Z.zip` from the [latest release](https://github.com/vitals5/ha-callbridge/releases/latest). Extract it into the configuration directory containing `configuration.yaml`. The archive includes the integration and both automation blueprints. Restart Home Assistant and add **CallBridge** under **Settings → Devices & services → Add integration**.

### Pair your Android phone

1. Install the signed `CallBridge-vX.Y.Z.apk` from the [latest release](https://github.com/vitals5/ha-callbridge/releases/latest).
2. In the Home Assistant sidebar, open **CallBridge → Devices**. Choose the phone's Companion notification service and create a pairing code.
3. Scan the QR code in CallBridge or open the pairing link on the same phone. Verify the HTTPS address and complete the permission checks.
4. Run the optional Companion wake test and choose **Finish setup**. To test two-way audio, call the phone from **Intercom** and allow microphone access in the browser.

[Pairing and permissions](docs/setup.md#pairing-and-permissions) · [Network and tunnel setup](docs/cloudflared.md) · [Device test matrix](docs/testing.md)

## Set up a doorbell call

In **CallBridge → Profiles**, edit the built-in door profile. Select your camera, choose **Two-way audio** and set **Talk to** to **Camera**. Answering starts hands-free audio. First check that you can hear and speak through the camera in Home Assistant. For a browser operator, choose **Browser** and join the call from **Intercom**. [Camera support and setup](docs/setup.md#camera-calls)

In a Home Assistant automation, select **CallBridge → Start a call**, then choose the device and profile. This equivalent YAML action rings every paired phone using the saved door profile.

```yaml
action: callbridge.start_call
data:
  target_device: all
  profile: door
```

The default **Unlock** button sends an event. It cannot open a lock until you configure an action or automation. Review the [English blueprint](blueprints/automation/callbridge/door_en.yaml) or [German blueprint](blueprints/automation/callbridge/door_de.yaml) before connecting access controls.

## How calls connect

CallBridge relays Opus or PCM16LE audio over secure WebSockets through your existing Home Assistant URL. No separate media host, STUN or TURN server, port forwarding or paid subscription is required. Home Assistant and any proxy that terminates TLS can access the relayed audio.

By default, Companion wakes the phone through its notification channel, which may use Google push. Optional persistent signaling keeps a direct connection to Home Assistant with a background notification.

## Development

[Architecture](docs/architecture.md) · [Wire protocol](docs/protocol.md) · [Build and verification](docs/testing.md)

Original code is distributed under the [MIT license](LICENSE). See the [bundled library notices](frontend/public/NOTICE.txt) and [native audio license](android/app/src/main/assets/opus-license.txt).
