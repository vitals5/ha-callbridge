Update **both** the Home Assistant integration and Android app. Restart HA, refresh the panel and install the signed APK over the previous version.

## Home Assistant integration

Use HACS or extract `CallBridge-HA-v0.1.4.zip` into the HA configuration directory. The flat `callbridge.zip` is for HACS. HA installs the aiortc dependency on first load.

- Two-way profiles with a camera now connect the phone microphone to the camera after answer. Choose **Browser** under **Talk to** to keep the previous operator workflow.
- Camera audio requires a compatible, reachable HA WebRTC provider with talkback. A snapshot or a stream name cannot establish compatibility. Verify the same entity in HA before relying on two-way audio.
- Profile and button icons are searchable. Choose a ringtone and default audio output per profile.
- Direct script actions report dispatch status. A failed dispatch leaves the call open.

## Android app

- Continuous full-duplex speech starts on answer. Use Mute for privacy.
- The camera image fills the available width. Call buttons appear above Hang up. Completing a requested unlock now continues the selected action.
- Automatic routing prefers the speaker for camera calls and announcements. Select a different output in the profile or during the call.
- Use Choose ringtone on the home screen and Selected on phone in the profile to play a device-specific sound.

Tested with simulated camera media. Actual talkback, sound levels, lock-screen behavior and Bluetooth routing depend on the target equipment.
