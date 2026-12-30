function reopenUserUnit(unit) {
    callDBus(
        "org.freedesktop.systemd1",
        "/org/freedesktop/systemd1",
        "org.freedesktop.systemd1.Manager",
        "RestartUnit",
        unit,
        "replace"
    );
}

var requestedClipqDesktop = null;
var requestedShortcutsDesktop = null;

function isClipq(window) {
    return window.resourceClass === "clipq" ||
        window.desktopFileName === "clipq";
}

function focusClipq(window) {
    if (requestedClipqDesktop !== null) {
        window.desktops = [requestedClipqDesktop];
        workspace.currentDesktop = requestedClipqDesktop;
        requestedClipqDesktop = null;
    }
    window.minimized = false;
    workspace.raiseWindow(window);
    workspace.activeWindow = window;
}

function openClipq() {
    requestedClipqDesktop = workspace.currentDesktop;
    reopenUserUnit("dot-copyq-history.service");
    var windows = workspace.stackingOrder;
    for (var index = windows.length - 1; index >= 0; index -= 1) {
        if (isClipq(windows[index])) {
            focusClipq(windows[index]);
            return;
        }
    }
}

registerShortcut(
    "dot-copyq-history-meta",
    "Open Clipboard History (Meta+V)",
    "Meta+V",
    openClipq
);

registerShortcut(
    "dot-copyq-history-ctrl",
    "Open Clipboard History (Ctrl+Grave)",
    "Ctrl+`",
    openClipq
);

registerShortcut(
    "dot-emoji-picker",
    "Open Dotfiles Emoji Picker",
    "Meta+.",
    function () { reopenUserUnit("dot-emoji-picker.service"); }
);

registerShortcut(
    "dot-shortcuts",
    "Show Keyboard Shortcuts",
    "Meta+?",
    function () {
        requestedShortcutsDesktop = workspace.currentDesktop;
        reopenUserUnit("dot-shortcuts.service");
    }
);

registerShortcut(
    "dot-safe-keystroke-paste",
    "Open Safe Keystroke Paste",
    "Meta+Shift+V",
    function () { reopenUserUnit("dot-safe-keystroke-paste.service"); }
);

registerShortcut(
    "dot-safe-keystroke-paste-cancel",
    "Cancel Safe Keystroke Paste",
    "Meta+Shift+C",
    function () { reopenUserUnit("dot-safe-keystroke-paste-cancel.service"); }
);

registerShortcut(
    "dot-paste-image-path",
    "Paste Clipboard Image as Temporary Path",
    "Meta+Shift+I",
    function () {
        // Ignore another activation while saving/waiting/typing; never kill a
        // running injection halfway through a key sequence.
        callDBus("org.freedesktop.systemd1", "/org/freedesktop/systemd1",
                 "org.freedesktop.systemd1.Manager", "StartUnit",
                 "dot-paste-image-path.service", "fail");
    }
);

registerShortcut(
    "dot-clipboard-probe",
    "Verify Clipboard Shortcuts",
    "",
    function () { reopenUserUnit("dot-clipboard-probe.service"); }
);

workspace.windowAdded.connect(function (window) {
    if (requestedShortcutsDesktop !== null && window.desktopFileName === "dot-shortcuts") {
        window.desktops = [requestedShortcutsDesktop];
        requestedShortcutsDesktop = null;
        window.minimized = false;
        workspace.raiseWindow(window);
        workspace.activeWindow = window;
    }
    if (requestedClipqDesktop !== null && isClipq(window)) {
        focusClipq(window);
    }
});
