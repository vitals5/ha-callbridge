Update **both** the Home Assistant integration and Android app. Restart Home Assistant, reload the panel and install the signed APK over the previous version. Existing pairings and primary camera settings are retained.

## Home Assistant

- **Start a call** now has two dropdowns for device and profile. End or update a call by choosing its device. Advanced YAML fields and existing call IDs still work.
- Add up to four video-only cameras to the primary camera. Only the primary camera can receive phone audio.
- On the HA go2rtc provider, negotiate camera and microphone audio separately so the two directions can use different codecs. Native camera providers retain their existing negotiation.
- Choose a vibration preset or specify a repeating pattern in milliseconds.

## Android

- Profile action buttons appear under the title, before the camera feeds.
- The home screen lists the ten most recent calls for this phone, subject to the HA history retention setting.
- CallBridge controls vibration while ringing and stops it on answer, dismissal or timeout. Android sound and interruption policies still apply.

## Installation and testing

Use HACS or extract `CallBridge-HA-v0.1.5.zip` into the HA configuration directory. The flat `callbridge.zip` is for HACS.

For Reolink select a live RTSP stream and enable the two-way audio preview in Home Assistant Labs where applicable. Verify talkback on that entity in HA. Tests used a simulated RTSP camera with different G.711 formats for receiving and speaking, a native WebRTC test camera and four additional feeds. Physical Reolink, Ring and phone hardware still require device testing.
