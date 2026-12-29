# Build and verification

Use Python 3.14, Node 22, JDK 17, Android SDK 36, Build Tools 35.0.0, NDK 27.2.12479018 and CMake 3.22.1. Install ktlint 1.7.1. Accept SDK licenses and set ANDROID_HOME before building. CMake downloads a checksum-pinned Opus source archive during configuration.

```sh
python -m venv .venv
. .venv/bin/activate
pip install homeassistant==2026.12.3 aiortc==1.18.0 numpy==2.3.2 PyTurboJPEG==1.8.3 av==19.0.2 pillow pytest pytest-asyncio ruff mypy
python scripts/check_clean_refs.py
ruff check custom_components scripts tests
mypy custom_components/callbridge
python -m pytest -q
(cd frontend && npm ci && npm run lint && npm test && npm run build)
(cd android && ktlint 'app/src/**/*.kt' '*.kts' 'app/*.kts' && ./gradlew testDebugUnitTest lintDebug assembleDebug)
python scripts/package.py
```

Install the debug package from android/app/build/outputs/apk/debug only on a test phone. The release key differs from the debug key. For tagged builds, update both app and manifest versions, increment versionCode and push the matching v-prefixed tag. The workflow expects ANDROID_SIGNING_KEY (base64 PKCS12) and ANDROID_SIGNING_PASSWORD as Actions secrets. Back up the key separately. Verify downloaded artifacts with SHA256SUMS.

## Integration test

Run scripts/smoke.py only against a disposable configured HA with a dummy notify.mobile_app_test service. Supply HA_URL and an administrator HA_TOKEN in the environment. The script creates and revokes two simulated devices, redeems a pairing code twice, rings a group, checks first-answer behavior, rejects access by the losing phone, relays PCM in both directions and exercises an action. It changes history and fires real events. Disable physical automations before testing.

Run **Android launch check** from the Actions tab to install the latest published APK on an Android 15 emulator and capture the onboarding screen. The job checks the downloaded checksums, process and visible UI. It does not pair with a server.

## Field matrix

Record phone model, OS, network, codec, timestamps, observed latency and outcome for each run. These are acceptance targets, not measurements.

| Scenario | Expected observation |
| --- | --- |
| Locked Android 14, 15 and 16 | Full-screen call with permission, actionable notification otherwise |
| Doze, persistent service off | Companion wakes the phone and reports visible ringing, target 1–4 s |
| Persistent service on | Silent status notification and direct socket invitation, target below 1 s |
| LAN, each codec | Browser and phone hear each other, target below 120 ms acoustic latency |
| LTE or 5G via tunnel | No inbound phone ports, target 120–280 ms acoustic latency |
| Upgrade and onboarding | Install over a paired phone, finish step 3, reopen on the home screen and revisit Permissions without changing SIM settings |
| Profile editor | At 360 px width, find a camera by name, add a script button and save. Reload, press from a simulated recipient and check a virtual switch |
| Two Android phones | Dial from the home screen, accept, alternate speakers and talk simultaneously |
| Bluetooth, speaker, earpiece | Route changes, mute and continuous speech after answer. Verify no residual capture after hangup |
| Two phones ringing | Decline one and answer the other. In a second run answer immediately and check the other stops |
| Camera intercom | Check live images, camera speaker, phone speaker and mute. Test Browser as a separate audio peer. |
| Ringtone | Select a local tone, select it in the profile and verify the corresponding notification channel. |
| Action while locked | Tap a button and complete unlock. Cancel unlock on a second call and check nothing runs. Check event call ID, device, profile and action with a harmless automation |
| Wi-Fi to LTE | Signaling reconnects or terminates cleanly. Lost media ends the call |
| Timeout, token revocation and HA restart | No stranded microphone or stale session access |
| Packet bursts | Buffer bounded, old speech discarded, gaps concealed, RTT and drops observable |
| Diagnostics | No URLs, credentials, button values, labels, images or voice recordings |

Measure acoustic latency with synchronized capture at both endpoints. The in-app echo probe only measures relay RTT. For a useful wake distribution collect at least 20 attempts per network and tier and report median, 95th percentile and misses separately.

## Call screen icons

The Android app includes the unmodified Material Design Icons font from `@mdi/font` 7.4.47 (Pictogrammers, Apache 2.0). The font, license and icon index ship in the APK. When updating the icon set, match the panel's `@mdi/svg` version, copy `fonts/materialdesignicons-webfont.ttf` to `android/app/src/main/res/font/mdi.ttf`, verify the package license and update the version and checksum in `scripts/icon_index.py`. After running `npm ci` in frontend, run `python3 scripts/icon_index.py` from the repository root. CI checks the committed index.

Run **Android launch check** with the call screen option enabled to render an isolated call with three configured icons on an Android 15 emulator. Inspect both theme captures for the door, gate, light and red hang-up button. The fixture is confined to the instrumentation APK. The default workflow still tests the signed release.
