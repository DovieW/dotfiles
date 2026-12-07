function adjustScreenBrightness(direction) {
    callDBus(
        "org.kde.Solid.PowerManagement",
        "/org/kde/Solid/PowerManagement/Actions/BrightnessControl",
        "org.kde.Solid.PowerManagement.Actions.BrightnessControl",
        "brightnessMax",
        function (maximum) {
            callDBus(
                "org.kde.Solid.PowerManagement",
                "/org/kde/Solid/PowerManagement/Actions/BrightnessControl",
                "org.kde.Solid.PowerManagement.Actions.BrightnessControl",
                "brightness",
                function (current) {
                    var target = Math.max(
                        0,
                        Math.min(maximum, current + direction * maximum / 5)
                    );
                    callDBus(
                        "org.kde.Solid.PowerManagement",
                        "/org/kde/Solid/PowerManagement/Actions/BrightnessControl",
                        "org.kde.Solid.PowerManagement.Actions.BrightnessControl",
                        "setBrightness",
                        Math.round(target)
                    );
                }
            );
        }
    );
}

registerShortcut(
    "dot-brightness-down",
    "Decrease Screen Brightness by 20%",
    "Monitor Brightness Down",
    function () { adjustScreenBrightness(-1); }
);

registerShortcut(
    "dot-brightness-up",
    "Increase Screen Brightness by 20%",
    "Monitor Brightness Up",
    function () { adjustScreenBrightness(1); }
);

const minimizedRemmina = new Map();

function toggleRemminaOnDesktop(number) {
    const desktop = workspace.currentDesktop;
    const target = workspace.desktops[number - 1];
    if (!target || target.id !== desktop.id) {
        return;
    }

    const active = workspace.activeWindow;
    if (active && active.normalWindow && active.minimizable &&
        active.resourceClass.toString() === "org.remmina.Remmina" &&
        active.caption !== "Remmina Remote Desktop Client") {
        minimizedRemmina.set(desktop.id, active.internalId.toString());
        active.minimized = true;
        return;
    }

    const windowId = minimizedRemmina.get(desktop.id);
    if (!windowId) {
        return;
    }
    minimizedRemmina.delete(desktop.id);

    const window = workspace.windowList().find(candidate =>
        candidate.internalId.toString() === windowId && candidate.minimized &&
        (candidate.onAllDesktops || candidate.desktops.some(item => item.id === desktop.id)) &&
        (candidate.activities.length === 0 || candidate.activities.includes(workspace.currentActivity))
    );
    if (window) {
        window.minimized = false;
        workspace.raiseWindow(window);
        workspace.activeWindow = window;
    }
}

for (const desktop of [1, 2, 3]) {
    registerShortcut(
        "dot-toggle-remmina-" + desktop,
        "Toggle Remmina on Desktop " + desktop,
        "",
        () => toggleRemminaOnDesktop(desktop)
    );
}
