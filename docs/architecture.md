# Architecture

One Home Assistant config entry owns the device directory, profiles, settings and bounded call log. Only administrators manage the panel and issue single-use browser credentials. A phone has its own identity and never receives a Home Assistant login. The server persists a token digest and the HMAC key in private HA storage. Treat backups as sensitive. Android protects credentials with a non-exportable Keystore key.

A service call invites one or more phones. An administrator can take the operator seat from the live panel for an automation. Calls initiated from a phone or panel reserve that seat for the initiator. The first answering phone wins. The server serializes transitions on the HA event loop and limits media to these two participants. No audio is recorded or transcoded. TCP head-of-line blocking can raise latency on lossy paths. Both endpoints limit buffered speech, prefer 20 ms Opus packets and offer push to talk.

The default wake path uses the existing Companion notification service, which may itself use Google push. No new push account is required. For operation without cloud push, start the optional persistent socket on the phone and select tier 2. Android may defer processes, restrict background service starts and suppress full-screen notifications. A broadcast is not a microphone grant. The receiver verifies the envelope before connecting. Only an explicit answer enables capture.

## Media extensions

Camera snapshots use HA's async_get_image on demand. A generic camera entity does not expose a raw duplex PCM socket. HA's [camera two-way audio](https://developers.home-assistant.io/docs/core/entity/camera/) depends on WebRTC negotiation, preview configuration and device support. A model-specific adapter must implement the AudioEndpointAdapter contract and handle codec conversion and camera access itself. Do not send HA credentials to a camera or a relay. Local Android speech synthesis can announce a one-way message without streaming microphone audio.

The default relay lives at the HA origin. An optional relay base points at an operator-controlled HTTPS reverse proxy forwarding the same audio path and authentication protocol. Running a separate media server would also require a trusted session registry and revocation path.
