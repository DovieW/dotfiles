# Instant Menu

Press **Fn+F8** on the IdeaPad or search for **Instant Menu**. The launcher
keeps its original desktop ID and command. Desktop Mods owns the menu and
connection handling. Dotfiles provides the system tools and shortcuts.
KWin centers Instant Menu on the built-in display whenever it is enabled,
even if an external screen is primary. With the laptop screen off, normal KDE
placement applies. Mirrored displays show the same content on both screens.

On the IdeaPad, the user service `dot-ideapad-displays` runs the Desktop Mods
display watcher at graphical login. With the lid open, connecting one external
monitor extends it above the primary laptop panel at 1920 × 1080 when supported.
Otherwise it keeps the monitor's available mode. The watcher preserves scaling
and enables KDE's Virtual Desktops Only on Primary Screen script. Manual layout
changes last until reconnect or the next login. Multiple external monitors and
closed-lid setups are left alone.

Use Displays to extend, mirror, choose one screen or move the previously active
window. Confirm layout changes within 15 seconds. The menu pin keeps Instant Menu above
other windows across workspaces and overrides auto-close for that visit. End presentation releases the temporary power,
notification and CopyQ changes. Customize reorders or hides sections.

With the panel and an external monitor active, Meta+D toggles laptop windows.
Four-finger gestures retain the global KDE action and Remmina exception.
Hardware brightness keys target only the built-in screen via a session D-Bus
helper. Shift uses one-point steps, including when the keyd helper intercepts
the keys during a remote session.

## Instant Connect

Click a Wi-Fi network or paired
Bluetooth device to connect immediately.
If the selected laptop radio is off, Instant Connect turns it on before connecting.

Turn on **Auto-close after connecting** to close the window when the selected
network or device is connected. Instant Connect remembers this setting and
keeps the window open if a connection fails.

- **Wi-Fi** scans and activates the selected saved NetworkManager profile. This
  can switch the active Wi-Fi connection. Manage profiles in NetworkManager.
- **Bluetooth** lists devices already paired in System Settings. Use Refresh
  devices after pairing another device. If the first attempt fails, the launcher
  clears the selected device's connection and retries. If Bluetooth stays busy,
  it backs off briefly, then can power-cycle the laptop adapter once if it has
  no connected devices, discovery, discoverability, or active LE advertisements.
  For devices that advertise stereo playback, it can also try A2DP directly.
  Pairings are preserved. If recovery fails, the launcher shows the errors.
  **Restart Bluetooth** is always visible. It checks for connected Bluetooth
  devices, then uses the desktop authorization prompt to restart the laptop's
  Bluetooth service. If you selected a device earlier, it retries that device
  after the restart.

Install with `bin/dotfiles apply --profile kubuntu-laptop --tags connection-check`.

On the IdeaPad Pro 5 16IAH10 (83JM), the airplane icon key opens Instant Connect.
Apply both the launcher and hardware remap with
`bin/dotfiles apply --profile kubuntu-laptop --tags connection-check,instant-connect-key`.
The airplane key appears as Go in Plasma's shortcuts. Plain F8 keeps its normal behavior.
See [Remapping laptop hardware keys on Plasma](hardware-keys.md) for the
diagnostic steps and the reason the extra-button device is reattached.

## Phone-triggered home Wi-Fi

Android Mods can send a home arrival hint to the IdeaPad after joining home
Wi-Fi. The receiver listens only on the laptop's Tailscale IPv4 address, using
port 8744, and accepts an empty `POST /v1/wifi/home` from the Galaxy through
the Tailscale interface. Put the phone's full MagicDNS name in
`~/.config/dot-wifi-home-peer` on the laptop and restart the receiver. Android
Mods uses the laptop's full MagicDNS name. HTTP 202 acknowledges the hint.
The laptop may still decide to leave the connection alone.

The watcher only switches to Tangerine from `green` or the saved S25 Ultra
hotspot profile, and only when the laptop has seen a matching access point
recently. If needed, it requests one scan and waits briefly. Turning Wi-Fi
off or disconnecting explicitly takes precedence. Requests never enable
the radio. Apply with `bin/dotfiles apply --profile kubuntu-laptop --tags wifi-resume`.

## Optional phone handoff

For one paired headset, Instant Connect can ask Tasker to pause the phone's
Bluetooth before connecting. Other phone Bluetooth accessories also disconnect
briefly. Create a Tasker HTTP Request event for `POST /7334` on port 7334, with
no quick response and a 10-second timeout. Set collision handling to
**Abort New Task** so a repeated request cannot interrupt Bluetooth restoration.
Give all four actions the same condition matching `%http_request_body` to a
private random token.

1. Run the Java Code below to request Bluetooth off through Tasker Settings.
   Enable **Continue Task After Error**.
2. Use HTTP Response with `%http_request_id`, status 200, and a text body of
   `%bt_connected`. Enable **Continue Task After Error** so a lost response
   cannot skip restoration. Instant Connect tries the laptop connection as
   soon as it receives `false`.
3. Wait 30 seconds.
4. Run Java Code to restore Bluetooth through Tasker Settings, verify
   `BluetoothAdapter.STATE_ON`, and retry once if needed.

On the S25 Ultra, Tasker's built-in Bluetooth actions could change the radio
state and then stall. These actions request the toggle through the same Tasker
Settings helper and check Android's public adapter state without waiting for
the helper's callback. They use Tasker Settings 2.0.

```java
adapter = android.bluetooth.BluetoothAdapter.getDefaultAdapter();
pkg = "com.joaomgcd.taskersettings";
request = new android.content.Intent();
request.setClassName(pkg, pkg + ".ServiceBackCompat");
request.putExtra(pkg + ".EXTRA_TYPE", "ToggleBluetooth");
request.putExtra(pkg + ".EXTRA_INPUT", "{\"value\":false}");
request.putExtra(pkg + ".EXTRA_PLUGIN_RECEIVER",
    (android.os.Parcelable) new android.os.ResultReceiver((android.os.Handler) null));
context.startService(request);
for (int i = 0; i < 30 && adapter.getState() != 10; i++) {
    Thread.sleep(100);
}
tasker.setVariable("bt_connected", adapter.getState() != 10);
```

For the restore action, repeat the setup through `EXTRA_PLUGIN_RECEIVER` with
`{"value":true}` as the input payload. Then run:

```java
for (int attempt = 0; attempt < 2 && adapter.getState() != 12; attempt++) {
    context.startService(request);
    for (int i = 0; i < 30 && adapter.getState() != 12; i++) {
        Thread.sleep(100);
    }
}
if (adapter.getState() != 12) {
    tasker.showToast("Phone Bluetooth did not turn back on.");
}
```

Set `~/.config/instant-connect/phone-handoff.json` (or its equivalent under
`XDG_CONFIG_HOME`) to a private JSON file with `host` (the phone's full
Tailscale MagicDNS name), `device` (the headset address), and `token` (the
same value used in Tasker). Keep the file mode at 0600. After handoff fails,
**Try laptop connection anyway**
retries the selected device without making another request to the phone. This
is useful if you manually disconnected the earbuds in the phone's Bluetooth
settings and Tasker still reports a link.

## Android Mods handoff

Once the phone implementation is verified, add an `android_mods` object to the
same private settings file. It has `host` (the phone's full Tailscale MagicDNS
name), `port` (the Android Mods listener's dedicated port), and `token`. Until
that object is configured, Instant Connect uses the existing Tasker settings
and lid close just releases laptop audio. Keep the old settings and disable
only the Tasker handoff profile after testing both handoff directions.

The Android Mods listener accepts `POST /v1/bluetooth/release` from Instant
Connect and `POST /v1/bluetooth/connect` after lid close. Both send a bearer
token and JSON with an `address` field containing the uppercase Bluetooth MAC
address. Restrict the listener to the private Tailscale connection. The mod
looks up the device in the phone's paired list. Respond with HTTP 200 and
`{"state":"disconnected"}` for a verified release, `{"state":"connected"}`
for a verified connection, or `{"state":"not_paired"}` for an unknown device.
Return a non-200 status if the operation cannot finish within the 12-second
client timeout.
