# Using an existing tunnel

Keep the existing HA hostname and HTTPS tunnel. Enable WebSocket upgrades and forward the Authorization header. Bypass caching for /api/callbridge/* and preserve the upgrade path for /api/callbridge/ws/*. Use HA's normal trusted proxy configuration, limited to your actual proxy. Do not expose a new port.

The clients use a 22-second heartbeat. Network changes can interrupt connections. Android retries signaling, with a short grace period for reconnection. A lost media channel terminates the call. Start a new call after changing networks if needed. TCP stalls can delay speech even when the audio bitrate is low. Opus targets 24 kbit/s of payload per direction. PCM uses 256 kbit/s per direction before overhead.

Check that neither Access login redirects nor browser challenges intercept pairing, snapshot or WebSocket requests. Interactive browser authentication at a reverse proxy is incompatible with these native requests. Preserve authentication and use a deployment that supports native clients. Avoid logging request bodies, authorization headers and WebSocket frames. Browser pairing links contain a temporary single-use code.

Leave relay_base_url empty for normal operation. An optional dedicated HTTPS reverse proxy can forward only the audio endpoint to the same HA instance. It receives call-scoped credentials and audio, so use only a trusted endpoint. A separate Docker relay is outside this release.
