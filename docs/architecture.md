# Architecture

One Home Assistant config entry owns the device directory, profiles, settings and bounded call log. Only administrators manage the panel and issue single-use browser credentials. A phone has its own identity and never receives a Home Assistant login. The server persists a token digest and the HMAC key in private HA storage. Treat backups as sensitive. Android protects credentials with a non-exportable Keystore key.

A service call invites one or more phones. The first answering phone wins. The server serializes transitions on the HA event loop. Browser and phone peers exchange compressed audio frames unchanged. Automation calls without camera audio allow one browser operator to join. Camera calls reserve the far end for the selected camera, even if a browser starts the call. The browser microphone stays off in that mode. Android starts continuous microphone capture only after consent. Muting replaces captured samples with silence. Browser intercom retains optional push to talk.

The default wake path uses the existing Companion notification service, which may itself use Google push. No new push account is required. For operation without cloud push, start the optional persistent socket on the phone and select tier 2. Android may defer processes, restrict background service starts and suppress full-screen notifications. A broadcast is not a microphone grant. The receiver verifies the envelope before connecting. Only an explicit answer enables capture.

## Media extensions

The phone connects only to HA over HTTPS and WSS. After answer, the integration creates a local aiortc peer with an empty ICE server list and sends an audio send/receive and video receive-only offer to the [HA camera provider](https://developers.home-assistant.io/docs/core/entity/camera/). The camera must expose a compatible WebRTC stream reachable from the HA host. Each provider controls its own configuration. No camera URL, ICE credentials or camera password are passed to Android. A working snapshot alone says nothing about audio support.

For this camera leg the server transcodes audio between the negotiated camera codec and 16 kHz mono Opus or PCM. A bounded microphone queue drops old frames. The video adapter keeps one JPEG in memory at up to 960 pixels wide and eight frames per second. During ringing or when the stream is unavailable the server refreshes the camera snapshot approximately once per second. Camera calls use more CPU and bandwidth than browser or phone intercom. No media is recorded. Closing the call cancels the session and closes the HA provider and local peer.

The default relay lives at the HA origin. An optional relay base points at an operator-controlled HTTPS reverse proxy forwarding the same audio path and authentication protocol. Running a separate media server would also require a trusted session registry and revocation path.
