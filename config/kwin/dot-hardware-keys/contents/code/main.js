function adjustScreenBrightness(action) {
    callDBus("io.github.doview.Panel", "/Panel", "io.github.doview.Panel", "Adjust", action);
}

for (const action of ["down-small", "up-small"]) {
    registerShortcut("dot-brightness-" + action, "Panel brightness " + action, "",
        () => adjustScreenBrightness(action));
}

// Keep KWin's own Show Desktop action available to the touchpad.
const hiddenByDesktop = new Map();
registerShortcut("dot-panel-desktop", "Show laptop desktop", "Meta+D", () => {
    const screens = workspace.screens;
    const panel = screens.find(screen => /^(eDP|LVDS|DSI)/i.test(screen.name));
    const key = workspace.currentDesktop.id + ":" + workspace.currentActivity;
    const saved = hiddenByDesktop.get(key);
    if (saved) {
        hiddenByDesktop.delete(key);
        for (const w of workspace.stackingOrder) {
            if (saved.has(String(w.internalId)) && w.minimized &&
                (!panel || w.output === panel)) w.minimized = false;
        }
        return;
    }
    if (!panel || screens.length < 2 || workspace.showingDesktop) {
        callDBus("org.kde.kglobalaccel", "/component/kwin",
            "org.kde.kglobalaccel.Component", "invokeShortcut", "Show Desktop");
        return;
    }
    const ids = new Set();
    for (const w of workspace.stackingOrder) {
        if (!w.normalWindow || w.output !== panel || !w.minimizable || w.minimized ||
            (!w.onAllDesktops && !w.desktops.some(d => d.id === workspace.currentDesktop.id)) ||
            (w.activities.length && !w.activities.includes(workspace.currentActivity))) continue;
        ids.add(String(w.internalId));
        w.minimized = true;
    }
    if (ids.size) hiddenByDesktop.set(key, ids);
});

registerShortcut(
    "dot-brightness-down",
    "Decrease Screen Brightness (5% at 20% and below)",
    "Monitor Brightness Down",
    function () { adjustScreenBrightness("down"); }
);

registerShortcut(
    "dot-brightness-up",
    "Increase Screen Brightness by 20%",
    "Monitor Brightness Up",
    function () { adjustScreenBrightness("up"); }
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
        ((active.resourceClass.toString() === "org.remmina.Remmina" &&
          active.caption !== "Remmina Remote Desktop Client") ||
         (active.resourceClass.toString() === "io.github.doview.Reminenow" &&
          active.caption !== "Reminenow"))) {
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

// Put new Reminenow sessions on the external output when the laptop is extended.
workspace.windowAdded.connect(window => {
    if (!window.normalWindow ||
        String(window.resourceClass) !== "io.github.doview.Reminenow" ||
        window.caption === "Reminenow") {
        return;
    }
    const screens = workspace.screens;
    const panel = screens.find(screen => /^(eDP|LVDS|DSI)/.test(screen.name));
    if (!panel || screens.length !== 2) {
        return;
    }
    const external = screens.find(screen => screen !== panel);
    if (window.output !== external && window.moveableAcrossScreens) {
        const fullscreen = window.fullScreen;
        workspace.sendClientToScreen(window, external);
        if (fullscreen && !window.fullScreen) {
            window.fullScreen = true;
        }
    }
});

// Keep Instant Menu off the presentation screen, even when that screen is primary.
function placeInstantMenu(window) {
    if (!window || window.transient || window.caption !== "Instant Menu" ||
        String(window.resourceClass) !== "io.github.doview.instant-wifi-connect") return;
    const panel = workspace.screens.find(screen => /^(eDP|LVDS|DSI)/i.test(screen.name));
    if (!panel) return;
    if (window.output !== panel && window.moveableAcrossScreens) {
        workspace.sendClientToScreen(window, panel);
    }
    const area = workspace.clientArea(KWin.PlacementArea, panel, workspace.currentDesktop);
    const frame = window.frameGeometry;
    frame.x = Math.round(area.x + Math.max(0, area.width - frame.width) / 2);
    frame.y = Math.round(area.y + Math.max(0, area.height - frame.height) / 2);
    window.frameGeometry = frame;
}

workspace.windowAdded.connect(placeInstantMenu);
workspace.windowActivated.connect(window => {
    // A pinned or minimized menu can be summoned again without creating a window.
    if (window && window.output && !/^(eDP|LVDS|DSI)/i.test(window.output.name)) {
        placeInstantMenu(window);
    }
});
