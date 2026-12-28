Initial testing release for Home Assistant and Android 9 or later.

- Install the integration through HACS or extract callbridge.zip into config/custom_components/callbridge.
- Install the signed APK and pair from the Devices tab.
- Verify both downloads against SHA256SUMS.

The default audio transport is Opus over secure WebSockets. PCM is available for troubleshooting. A camera preview does not provide a camera talkback endpoint. Physical Android wake, lock-screen, audio routing and mobile network testing remain open. Do not rely on this release for emergencies.
