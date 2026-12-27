from pathlib import Path

root = Path("src/main/java/dev/astra/client")
manager = root / "module/ModuleManager.java"
text = manager.read_text(encoding="utf-8")

text = text.replace(
    '    private static int inventoryActionCooldown;\n',
    '    private static int inventoryActionCooldown;\n'
    '    private static double originalGamma;\n'
    '    private static boolean gammaCaptured;\n'
)
text = text.replace(
    '        add("Nametags", "Enhanced name labels (planned)", ModuleCategory.RENDER);\n',
    '        add("Nametags", "Enhanced name labels (planned)", ModuleCategory.RENDER);\n'
    '        add("Gamma", "Brightens the game while enabled", ModuleCategory.RENDER);\n'
)
text = text.replace(
    '        if (mc.player == null || mc.level == null || mc.gameMode == null) return;\n',
    '        if (mc.options != null) {\n'
    '            if (isEnabled("Gamma")) {\n'
    '                if (!gammaCaptured) {\n'
    '                    originalGamma = mc.options.gamma().get();\n'
    '                    gammaCaptured = true;\n'
    '                }\n'
    '                mc.options.gamma().set(16.0);\n'
    '            } else if (gammaCaptured) {\n'
    '                mc.options.gamma().set(originalGamma);\n'
    '                gammaCaptured = false;\n'
    '            }\n'
    '        }\n'
    '        if (mc.player == null || mc.level == null || mc.gameMode == null) return;\n'
)
if 'add("Gamma"' not in text or 'mc.options.gamma().set(16.0)' not in text:
    raise SystemExit("Could not safely apply Gamma feature patch.")
manager.write_text(text, encoding="utf-8")

gui = root / "gui/ClickGuiScreen.java"
g = gui.read_text(encoding="utf-8")
g = g.replace('private static final int PANEL = 0xF0141220;',
              'private static final int PANEL = 0xFF101018;')
g = g.replace('private static final int PANEL_ALT = 0xFF211A30;',
              'private static final int PANEL_ALT = 0xFF1C1B25;')
g = g.replace('private static final int TEXT = 0xFFF2EDFA;',
              'private static final int TEXT = 0xFFFFFFFF;')
g = g.replace('private static final int MUTED = 0xFFAAA0B8;',
              'private static final int MUTED = 0xFFD0CADB;')
g = g.replace('private int panelX, panelY, panelW = 430, panelH = 270;',
              'private int panelX, panelY, panelW = 560, panelH = 360;')
g = g.replace('        renderBackground(g, mouseX, mouseY, partialTick);\n', '')
g = g.replace('g.fill(0, 0, width, height, 0x99070010);',
              'g.fill(0, 0, width, height, 0xA0000000);')
g = g.replace('g.fill(sideX, sideY, sideX + 112, panelY + panelH - 12, 0xAA0D0A14);',
              'g.fill(sideX, sideY, sideX + 112, panelY + panelH - 12, 0xFF0B0B11);')
g = g.replace('"CLIENT  /  0.1.0"', '"CLIENT  /  0.2.2.1"')
g = g.replace('false);', 'true);')
if 'renderBackground(g, mouseX, mouseY, partialTick);' in g:
    raise SystemExit("Could not remove vanilla background rendering call.")
if 'private static final int PANEL = 0xFF101018;' not in g:
    raise SystemExit("Could not apply opaque GUI panel.")
gui.write_text(g, encoding="utf-8")

props = Path("gradle.properties")
p = props.read_text(encoding="utf-8")
p = p.replace("mod_version=0.2.0", "mod_version=0.2.2.1")
props.write_text(p, encoding="utf-8")
