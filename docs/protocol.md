# CallBridge v1

All routes start at /api/callbridge. Use TLS. Never put bearer credentials in a query. Administrators use the HA API for GET/DELETE devices, POST calls and POST control. Pairing links carry an HTTPS origin and a single-use random code valid for 300 seconds. POST pair/exchange with JSON containing code to obtain device_id, token, wake_secret, notify, internal_url and external_url. Treat links like temporary passwords.

The Android wake command targets uk.vsnet.callbridge.wake.CompanionBroadcastReceiver. The four String extras are call_id, ts_unix_s, nonce and sig. Sign the first three values joined with ASCII pipes using HMAC-SHA256 with the UTF-8 wake_secret as key. Encode the digest as lowercase hex. Reject skew over 60 seconds and repeated nonces.

Connect to ws/signal with a device bearer header. A browser obtains a one-use ticket from control and sends it in the first JSON message. Each message contains v=1, type, call_id (empty outside calls) and ts_ms (Unix milliseconds). The server sends call.invite with display fields, audio_mode, actions, codecs, timeout_s, snapshot_url and audio_token. Clients send call.ringing, call.accept (codec, sample_rate=16000, frame_ms=20), call.reject, call.busy, call.hangup or call.action (action_id, optional hangup). call.answered_elsewhere releases losing phones. call.active starts media. call.update refreshes display data. audio.stats carries rtt_ms, jitter_ms, dropped_frames and buffer_ms. Use ping/pong every 22 seconds.

A device can send `test` for itself. Administrators can POST `{"op":"test","device_id":"…"}` to control. Both issue a tier-one alert with `wake_test=true` and no profile actions or camera. Close the alert with call.hangup. Phone-originated calls use plain two-way audio.

Only the administrator profile editor can bind an action to an HA service. A stored button may include `"execute":{"service":"script.turn_on","entity_id":"script.chime"}` with optional static `data`. The bridge snapshots these bindings when starting the call and omits them from signaling. Only a current recipient may submit a button ID. A bound button is consumed once across all recipients before dispatch. The bridge emits callbridge_action_pressed and reports dispatch exceptions as callbridge_action_failed with the same identifiers. Replacing buttons via the call update service removes the bindings. Action overrides at call start are event-only.

Use the participant's short-lived audio_token as bearer for GET snapshot/{call_id} and WSS ws/audio/{call_id}. Browsers send the latter credential in the first text frame. Access ends on removal or hangup. Subsequent frames use network byte order for the header.

| Offset | Bytes | Value |
|---|---|---|
|0|1|Version 1|
|1|1|Audio 1, keepalive 2, probe 3, reply 4|
|2|1|Opus 1 or PCM16LE 2|
|3|1|PTT 1, silence 2, mute 4, bitwise OR|
|4|2|Sequence modulo 65536|
|6|4|Relative milliseconds modulo 2^32|
|10|2|Payload bytes|
|12|variable|One 20 ms mono packet at 16 kHz, 640 bytes for PCM|

Control frames have no payload. The relay answers probes with the original sequence and timestamp. RTT therefore measures the path to HA, not acoustic latency.

## Camera sessions and action results

An invite with `camera_audio=true` reserves audio for the winning phone and the HA camera. The panel retains call control. The microphone cannot be redirected to another camera mid-call. `camera.status` reports `duplex`, `listen` or `unavailable`. The client opens `video_url` at `ws/video/{call_id}` using the same scoped authentication as audio. Each binary message contains one image. Video and audio use separate sockets so late images do not queue ahead of speech.

For `call.action`, the server returns `action.result` with the original action ID and a status of `sent`, `event`, `duplicate` or `failed`. Direct actions with hangup wait for HA dispatch before ending the call. A dispatch error leaves controls available and emits a redacted failure event. Action data and provider errors stay off the signaling channel.

The ordered `video_urls` array contains up to five scoped paths. The original `video_url` and slot 0 address the primary camera. The optional query parameter `slot` selects a configured index, never an entity ID. Additional cameras only offer a receive-only video track. The HA go2rtc provider uses separate receive-only and send-only audio transceivers on the primary session to allow different RTSP codecs in each direction.

Device `ready` includes `recent` in newest-first order. A device can request `history.get` and receive `history` with that same list. Only the authenticated device's last ten non-test outcomes within retention are visible. Entries include Unix time in seconds, profile, result and, on new records, title and outgoing flag.
