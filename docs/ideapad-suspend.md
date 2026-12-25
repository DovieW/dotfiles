# Closed-lid recovery

The IdeaPad runs closed for up to five hours. A firmware upgrade during
uptime left the loaded NVIDIA driver without its matching GSP file. The
last suspend stopped logging at entry, followed by a 104°C boot sample.
Earlier resumes succeeded with the same firmware error. Causality is open.

Use Ubuntu APT's built-in exclusion before driver installation. This costs
about one firmware package per upgrade until reviewed cleanup, avoids a
boot hook and covers unattended cleanup. Revisit if disk usage grows.
Use the existing root sleep controller, logind signals, GLib timers and
Intel coretemp. These ship with the system, require no new licenses,
desktop interaction, network service or third-party skills. No dedicated
skill is needed. An extra daemon or GUI would duplicate lid tracking and
add deployment and startup costs. Keep CLI status and journal diagnostics.

The observed package critical limit is 105°C. Choose 100°C for 60 seconds
with a closed lid as a local emergency policy. A ten-second poll trades a
small wakeup cost for early detection. A normal poweroff risks unsaved work.
Never power off merely because sleep failed. Back off repeated rapid wakes
to avoid the previously observed ten-per-minute loop. Revisit thresholds
if normal closed workloads sustain this heat or the hardware changes.

Userspace cannot recover a frozen kernel. No hardware watchdog is exposed.
Hibernation is currently unavailable. Do not weaken protected memory or
force a reset. Revisit if firmware or kernel support changes.

## Low battery

KDE warns at 20% and starts its cancellable 60-second countdown at 5%.
The default action on this laptop is suspend. UPower retains its independent
2% emergency action (currently power off). Save work when warned.

On December 15, 2026, all six suspend attempts at 5% and 4% returned
within three seconds with BAT0 wake events. The ACPI alarm was 7.551 Wh,
about 10% of full capacity. The [Linux ACPI battery driver](https://github.com/torvalds/linux/blob/v7.0/drivers/acpi/battery.c)
can request a wake at or below that threshold or on a critical battery flag.

On the IdeaPad Pro 5 16IAH10, dot-sleep-safety lowers a higher BAT0 alarm
to 3% of current full energy at service start and on sleep preparation.
It leaves disabled or lower alarms alone. Compare BAT0/alarm with energy_now
and energy_full under /sys/class/power_supply (all in microwatt-hours).
The driver reports its stored setting. Firmware behavior needs a natural
low-battery sleep test. Check dot-charge export and the sleep journal for
entry energy, wake sources, duration and AC status. Heavy load during the
countdown or prolonged sleep can still exhaust the margin. The 15-hour
hibernation timer cannot guarantee session recovery.

## Transport and sustained warmth

Use **Backpack Mode** in the application launcher to request sleep before
packing. Confirm sleep before moving the laptop. If it wakes unexpectedly,
shut down before packing. Keep it unplugged and ventilated. This one-shot
action uses systemd like the existing sleep command and preserves normal
closed-lid use at a desk. The searchable KDE launcher and existing safety
service avoid another background process, dependency or proprietary tool.

Two closed-lid sessions reached 74°C, including one with the discrete GPU
suspended. The five-hour timer and emergency shutdown leave a gap. Start
a two-minute timer at 65°C and reset below 62°C to tolerate small dips.
Treat this as a local preference, not a chassis or battery safety rating.
The controller cannot detect a bag. Heavy closed-lid desk use can also
trigger sleep. Revisit after observing normal desk workloads. Retain the
independent emergency path even if suspend stalls. Check the journal with
`journalctl -u dot-sleep-safety`.
