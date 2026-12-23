// A separate service per press lets the last successful clipboard owner
// survive a failed capture. Avoid starting a second systemd-run launcher.
let lastCapture = 0;
function capture(unit) {
    const now = Date.now();
    if (now >= lastCapture && now - lastCapture < 100) return;
    lastCapture = now;
    callDBus(
        "org.freedesktop.systemd1",
        "/org/freedesktop/systemd1",
        "org.freedesktop.systemd1.Manager",
        "StartUnit",
        unit + "@" + now + ".service",
        "fail"
    );
}

function restartUnit(unit) {
    callDBus(
        "org.freedesktop.systemd1",
        "/org/freedesktop/systemd1",
        "org.freedesktop.systemd1.Manager",
        "RestartUnit",
        unit,
        "replace"
    );
}

registerShortcut(
    "dot-flameshot-region-clipboard",
    "Copy Rectangular Screenshot",
    "Meta+Shift+S",
    function () { restartUnit("dot-flameshot-region-clipboard.service"); }
);

registerShortcut(
    "dot-flameshot-full-clipboard",
    "Copy Full Screen Screenshot",
    "Print",
    function () { capture("dot-flameshot-full-clipboard"); }
);

registerShortcut(
    "dot-active-window-clipboard",
    "Copy Active Window Screenshot",
    "Alt+Print",
    function () { capture("dot-active-window-clipboard"); }
);

registerShortcut(
    "dot-flameshot-region-editor",
    "Edit Rectangular Screenshot",
    "Meta+Ctrl+Shift+S",
    function () { restartUnit("dot-flameshot-region-editor.service"); }
);

registerShortcut(
    "dot-luna-ocr-region",
    "Copy Text from Screen Region",
    "Meta+Shift+T",
    function () { restartUnit("dot-luna-ocr-region.service"); }
);

registerShortcut(
    "dot-luna-assist-region",
    "Ask AI about Screen Region",
    "Meta+Shift+L",
    function () { restartUnit("dot-luna-assist-region.service"); }
);

registerShortcut(
    "dot-screenshots-probe",
    "Verify Screenshot Shortcuts",
    "",
    function () { restartUnit("dot-screenshots-probe.service"); }
);
