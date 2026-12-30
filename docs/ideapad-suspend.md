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

For long closed-lid work on a ventilated surface, keep the immediate
power-saver switch and five-hour deadline. In a previous session the GPU
slept while CPU temperature reached 74°C. Power saver allowed full boost.
Reuse the existing controller to set [Intel max_perf_pct](https://www.kernel.org/doc/html/latest/admin-guide/pm/intel_pstate.html)
to at most 40% on closure and 25% at 65°C until below 60°C. These caps
limit CPU performance, not watts. Restore the prior ceiling on opening
unless another tool changed it. Permit NVIDIA runtime suspend immediately
using PCI auto and log activity transitions without polling nvidia-smi.
Active clients can keep the GPU awake. Never kill apps or unbind a display.

Request suspend after a minute at or above 90°C with the lid closed.
Keep the independent 100°C emergency shutdown. These CPU thresholds are
local preferences and cannot establish safe battery or surface temperature.
Keep vents clear. Sleep before packing. Revisit caps if closed workloads
are too slow or remain hot. Inspect with `journalctl -u dot-sleep-safety`.

## December 2026 investigation

The active resume partition and offset matched the 64 GiB swapfile. The
only observed protected memory holder was Bitwarden Desktop. Linux prevents
hibernation while [secret memory](https://man7.org/linux/man-pages/man2/memfd_secret.2.html)
is in use. Keep protection enabled and make app exit a deliberate user action.

The IdeaPad exposes an Intel TCO device. Ubuntu blacklists its module and
there was no registered hardware watchdog. The [Linux 7.0 driver](https://github.com/torvalds/linux/blob/v7.0/drivers/watchdog/iTCO_wdt.c#L557-L597)
stops an active watchdog during S0 suspend. Enabling it could introduce hard
resets and still leave the suspended interval uncovered. Revisit only with
hardware that demonstrably covers the affected interval.

On PZCN55WW the local DSDT methods _Q37 and _Q38 set opposite power states,
notify ADP0 and BAT0, then call PNOT. The collected tables declare PNOT
externally but contain no matching definition. A separate thermal zone
method calls MXTP, also unresolved. PNOT errors occurred inside 21 of 41
completed sleep cycles before the interrupted suspend. They cannot establish
the cause of a freeze. The last journal stopped just after filesystem sync.
Keep EC notifications intact. On a ventilated desk, compare a supervised
sleep with stable power to one with an adapter transition, checking the
journal, cooling interfaces, temperatures and physical fan operation after
each. Stop on abnormal heating. Keep the system shut down for bag transport.
