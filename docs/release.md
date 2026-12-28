## Home Assistant integration

- Update CallBridge through HACS using the standard `callbridge.zip` asset. Restart Home Assistant and reopen the side panel.
- For manual installation, extract `CallBridge-HA-v0.1.2.zip` into the Home Assistant configuration directory. It contains the integration and both automation blueprints.
- Local icons and light and dark logos now ship with the integration. Profiles support entity search, single captions, scripts and other actions.

## Android app

Install `CallBridge-v0.1.2.apk` over the previous version to keep your pairing. The launcher, setup, home and wake test screens now use the CallBridge artwork. Check downloads against SHA256SUMS.

- Android handles the calling account automatically and explains when it uses notifications. No SIM changes are needed.
- Select **Finish setup** in step 3. The app remembers your choice for this phone. The home screen shows connection status, paired phones and links to permissions and testing.
- The optional Companion wake test has a dedicated close button. Start a two-way call from Intercom to test audio.

Existing buttons continue to send events. A direct action also sends the event. Keep **Send event only** when an automation already handles the action. Each recipient can trigger the configured action, so use trusted phones and test with a harmless script first.

Physical lock-screen behavior, audio routing and mobile network performance still need testing on your devices.
