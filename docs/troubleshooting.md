# Troubleshooting

| Symptom | Checks |
| --- | --- |
| Sidebar missing | Sign in as an administrator, confirm the config entry loaded and reload the frontend. Check that the bundle at /callbridge-assets/panel.js loads. |
| No phone choices | Check the Android Companion registration and the notify.mobile_app_* action in HA. Enable push or local push on that device. |
| Pairing rejected | Use a fresh code and a trusted HTTPS origin. Ten exchange attempts per address per minute are allowed. Check the phone clock and the certificate chain. |
| No wake | Verify automatic time, notification access and the exact Companion target. Run the test from the panel with the phone locked. Check Companion command permissions and whether Android has force-stopped either app. Try persistent signaling. |
| Notification appears without full screen | Check full-screen access, lock-screen visibility, importance, DND and battery policy. Android can show a heads-up notification while unlocked. |
| Audio missing | Use an HTTPS browser with AudioWorklet, allow microphone access, check routing and mute, then try PCM. Confirm the operator joined an automation call. Check for HTTP 101 on both sockets. |
| Echo or delay | Use an earpiece, lower speaker volume or hold the talk button in PTT mode. Check dropped frames and RTT. Try Opus and adjust the target buffer. |
| Unexpected disconnect | Check the configured timeout, maximum duration, proxy idle limits and reachability of the optional audio host. |
| Missing snapshot | Check the camera entity and image support. Access ends when the call closes. |

Download anonymous diagnostics in History. It contains counts, outcomes, codec and timing measurements only. Avoid sharing raw HA logs, device storage or pairing links.

## Platform references

- [Companion broadcast command and data types](https://companion.home-assistant.io/docs/notifications/notification-commands/#broadcast-intent)
- [Companion high-priority delivery](https://companion.home-assistant.io/docs/notifications/critical-notifications/)
- [Android background service restrictions](https://developer.android.com/develop/background-work/services/fgs/restrictions-bg-start)
- [Android full-screen intent access](https://developer.android.com/about/versions/14/behavior-changes-14)
