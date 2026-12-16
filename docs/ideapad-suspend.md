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

Keep the KDE warning at 20% and start its critical countdown at 15%.
PowerDevil checks again after 60 seconds and on resume. The action stays
at the system default. On this IdeaPad it was suspend. The countdown
can be cancelled to finish work or connect power.

On December 15, 2026, the IdeaPad slept for 11 minutes at 15%. At 5%
and 4%, all six attempts returned within three seconds with BAT0 wake
events. The ACPI alarm was 7.551 Wh, about 10% of full capacity. Linux
can request a wake below that alarm. The earlier countdown leaves room
for the minute of continued use and sleep drain. It cannot prevent a
later battery wake. KDE can restart its countdown independently of the
closed-lid controller's five-minute retry delay.

Keep the firmware alarm, UPower emergency action and protected memory
intact. The 15-hour hibernation timer cannot guarantee session recovery.
Check the next natural low-battery event with dot-charge export and
the sleep journal. Compare stored energy at entry with BAT0/alarm
(in microwatt-hours), sleep duration, wake sources and AC status.
Revisit the margin if the battery capacity or alarm changes materially.
