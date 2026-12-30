import runpy
import shutil
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch


class PanelWidgets(unittest.TestCase):
    def setUp(self):
        cli = runpy.run_path(str(Path(__file__).parents[1] / "bin/dotfiles"))
        self.env = cli["panel_preferences"].__globals__

    def test_preferences_follow_profile(self):
        for name, profile in self.env["panel_profiles"]().items():
            prefs = self.env["panel_preferences"](name)
            self.assertEqual("org.kde.plasma.panelspacer" in prefs, profile["spacers"])
            self.assertEqual(prefs["org.kde.plasma.digitalclock"]["Appearance"]["showDate"],
                             str(profile["show_date"]).lower())
            tasks = prefs["org.kde.plasma.icontasks"]["General"]
            self.assertEqual(tasks["sortingStrategy"], "1")
            self.assertEqual(tasks["unhideOnAttention"], "false")
            self.assertEqual(tasks["showOnlyCurrentDesktop"], "true")
            self.assertNotIn("launchers", tasks)
            self.assertEqual(prefs["org.kde.plasma.battery"]["General"]["showPercentage"], "true")

    @unittest.skipUnless(shutil.which("node"), "needs JS runtime")
    def test_fresh_repeat_and_nested_drift(self):
        # Simulate Plasma with arbitrary IDs and one local preference.
        harness = """
const assert = require("node:assert/strict");
let live = [], result, writes = 0;
function print(value) { result = value; }
function panels() { return live.slice(); }
function desktops() { return []; }
class Panel {
    constructor() { this.ws = []; live.push(this); }
    get widgetIds() { return this.ws.map(w => w.id); }
    widgetById(id) { return this.ws.find(w => w.id === id); }
    widgets(type) { return this.ws.filter(w => !type || w.type === type); }
    addWidget(type) {
        const w = {type, id: 80 + this.ws.length, configGroups: ["567"],
            data: {"Applets/567/plugin": "org.kde.plasma.battery", local: "keep"},
            readConfig(k,d) { return this.data[this.currentConfigGroup.concat(k).join("/")] ?? d; },
            writeConfig(k,v) { writes++; this.data[this.currentConfigGroup.concat(k).join("/")] = v; },
            reloadConfig() {}};
        this.ws.push(w);
        return w;
    }
}
"""
        for name in self.env["panel_profiles"]():
            with patch.dict(self.env, panel_screen_width=lambda: 1600):
                setup = self.env["panel_profile_script"](name)
                probe = self.env["panel_widget_script"](name)
                sync = self.env["panel_widget_script"](name, True)
            script = harness + f"""
function setup() {{ {setup} }}
function check() {{ {probe}
return JSON.parse(result); }}
function sync() {{ {sync} }}
setup();
assert.ok(check().length);
sync();
assert.deepEqual(check(), []);
const tray = live[0].widgets("org.kde.plasma.systemtray")[0];
setup();
const before = writes;
sync();
assert.equal(before, writes);
assert.equal(live.length, 1);
assert.equal(live[0].widgets(tray.type)[0], tray);
assert.equal(tray.data.local, "keep");
delete tray.data["Applets/567/Configuration/General/showPercentage"];
assert.deepEqual(check(), ["org.kde.plasma.battery/General/showPercentage"]);
assert.equal(before, writes);
sync();
assert.equal(before + 1, writes);
assert.deepEqual(check(), []);
tray.configGroups = [];
assert.deepEqual(check(), ["missing org.kde.plasma.battery"]);
new Panel();
assert.throws(setup, /Multiple panels/);
"""
            with self.subTest(profile=name):
                subprocess.run(["node"], input=script, text=True, check=True)
