// Top bar + floating dock. apply.sh --panels runs this with Plasma's scripting API.
// It removes your current panels first. apply.sh saves them, and --undo brings them back.
var LAUNCHERS = ["preferred://filemanager", "preferred://browser",
                 "applications:org.kde.konsole.desktop", "applications:systemsettings.desktop"];

function cfg(w, group, key, value) {
    w.currentConfigGroup = [group];
    w.writeConfig(key, value);
}
function has(id) { return knownWidgetTypes.indexOf(id) !== -1; }
function color(hex, alpha) { return { enabled: true, sourceType: 0, custom: hex, alpha: alpha }; }
function corners(r) {
    return { enabled: true, corner: { topLeft: r, topRight: r, bottomRight: r, bottomLeft: r } };
}

// Panel Colorizer turns the panel into a rounded island. Without it you get a normal floating panel.
function island(panel, radius, alpha) {
    if (!has("luisbocanegra.panel.colorizer")) return;
    function pill(bg, border, a) {
        return { enabled: true, backgroundColor: color(bg, 1), radius: corners(Math.max(radius - 4, 6)),
                 border: { enabled: true, width: 1, color: color(border, a) } };
    }
    var c = panel.addWidget("luisbocanegra.panel.colorizer");
    cfg(c, "General", "isEnabled", true);
    cfg(c, "General", "hideWidget", true);
    cfg(c, "General", "globalSettings", JSON.stringify({
        panel: { normal: {
            enabled: true, blurBehind: true,
            backgroundColor: color("#121110", alpha), radius: corners(radius),
            border: { enabled: true, width: 1, color: color("#2E2C29", 1) },
            shadow: { background: { enabled: true, color: color("#000000", 0.45), size: 10, xOffset: 0, yOffset: 2 } }
        } },
        widgets: {
            hovered: pill("#1D1B19", "#2E2C29", 1),
            expanded: pill("#1D1B19", "#E8825A", 0.85),
            needsAttention: pill("#2A1D17", "#E8825A", 1)
        },
        nativePanel: { background: { enabled: false, opacity: 1, shadow: false }, floatingDialogs: true }
    }));
}

panels().forEach(function (p) { p.remove(); });

var bar = new Panel;
bar.location = "top";
bar.height = 42;
bar.floating = true;
bar.lengthMode = "fill";
bar.addWidget("org.kde.plasma.kickoff");
bar.addWidget("org.kde.plasma.appmenu");
bar.addWidget("org.kde.plasma.panelspacer");
var clock = bar.addWidget("org.kde.plasma.digitalclock");
cfg(clock, "Appearance", "showDate", true);
cfg(clock, "Appearance", "dateDisplayFormat", "BelowTime");
cfg(clock, "Appearance", "dateFormat", "custom");
cfg(clock, "Appearance", "customDateFormat", "ddd d MMM");
bar.addWidget("org.kde.plasma.panelspacer");
if (has("org.davidvega.batterypill")) bar.addWidget("org.davidvega.batterypill");
bar.addWidget("org.kde.plasma.systemtray");
island(bar, 12, 0.96);

var dock = new Panel;
dock.location = "bottom";
dock.height = 50;
dock.floating = true;
dock.hiding = "dodgewindows";
dock.lengthMode = "fit";
dock.alignment = "center";
var tasks = dock.addWidget("org.kde.plasma.icontasks");
cfg(tasks, "General", "launchers", LAUNCHERS);
island(dock, 14, 0.86);
