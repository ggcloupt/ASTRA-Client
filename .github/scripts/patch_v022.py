from pathlib import Path
import re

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
    '                mc.options.gamma().set(1.0);\n'
    '            } else if (gammaCaptured) {\n'
    '                mc.options.gamma().set(originalGamma);\n'
    '                gammaCaptured = false;\n'
    '            }\n'
    '        }\n'
    '        if (mc.player == null || mc.level == null || mc.gameMode == null) return;\n'
)
if 'add("Gamma"' not in text or 'mc.options.gamma().set(1.0)' not in text:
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
# Compact, fixed-size window: deliberately smaller than both previous layouts.
g = re.sub(r'private int panelX, panelY, panelW = \d+, panelH = \d+;',
           'private int panelX, panelY, panelW = 440, panelH = 280;', g)
g = g.replace('        renderBackground(g, mouseX, mouseY, partialTick);\n', '')
g = g.replace('g.fill(0, 0, width, height, 0x99070010);',
              'g.fill(0, 0, width, height, 0xA0000000);')
g = g.replace('g.fill(sideX, sideY, sideX + 112, panelY + panelH - 12, 0xAA0D0A14);',
              'g.fill(sideX, sideY, sideX + 112, panelY + panelH - 12, 0xFF0B0B11);')
g = g.replace('"CLIENT  /  0.1.0"', '"CLIENT  /  0.2.3.2"')
# Remove font shadows: keep vanilla font rendering, no extra shadow pass.
g = g.replace(', PURPLE, true);', ', PURPLE, false);')
g = g.replace(', MUTED, true);', ', MUTED, false);')
g = g.replace(', TEXT, true);', ', TEXT, false);')
g = g.replace('active ? TEXT : MUTED, true);', 'active ? TEXT : MUTED, false);')
g = g.replace('module.enabled() ? TEXT : MUTED, true);',
              'module.enabled() ? TEXT : MUTED, false);')
if 'renderBackground(g, mouseX, mouseY, partialTick);' in g:
    raise SystemExit("Could not remove vanilla background rendering call.")
if 'panelW = 440, panelH = 280;' not in g:
    raise SystemExit("Could not apply compact GUI dimensions.")
if ', TEXT, true);' in g or ', MUTED, true);' in g or ', PURPLE, true);' in g:
    raise SystemExit("A text shadow call remains unexpectedly.")
gui.write_text(g, encoding="utf-8")

props = Path("gradle.properties")
p = props.read_text(encoding="utf-8")
p = p.replace("mod_version=0.2.0", "mod_version=0.2.3.2")
props.write_text(p, encoding="utf-8")


# First PvP tranche: automatic axe/mace selection against the visible crosshair target.
manager = root / "module/ModuleManager.java"
m = manager.read_text(encoding="utf-8")
m = m.replace("import net.minecraft.client.Minecraft;\n",
              "import net.minecraft.client.Minecraft;\n"
              "import net.minecraft.network.chat.Component;\n"
              "import net.minecraft.world.entity.LivingEntity;\n"
              "import net.minecraft.world.phys.EntityHitResult;\n")

# Track the original hotbar slot for a temporary mace selection.
class_anchor = "public final class ModuleManager {\n"
if class_anchor not in m:
    class_anchor = "public class ModuleManager {\n"
if class_anchor not in m:
    raise SystemExit("Could not find ModuleManager class declaration.")
if "private static boolean maceSwapActive;" not in m:
    m = m.replace(class_anchor, class_anchor + """    private static boolean maceSwapActive;
    private static int maceOriginalSlot = -1;
    private static int maceSelectedSlot = -1;
    private static int maceRestoreDelayTicks = -1;
""", 1)
tick_anchor = '        if (mc.player == null || mc.level == null || mc.gameMode == null) return;\n'
if tick_anchor not in m:
    raise SystemExit("Could not find client tick insertion point for PvP helpers.")
m = m.replace(tick_anchor, tick_anchor +
              '        if (mc.screen == null && mc.player.containerMenu == mc.player.inventoryMenu) {\n'
              '            tryAutoWeaponSwitch(mc);\n'
              '        }\n', 1)
helper = r'''
    private static void tryAutoWeaponSwitch(Minecraft mc) {
        // Restore only after the fall ends, and only if the player has not manually
        // changed away from the mace slot in the meantime.
        if (maceSwapActive) {
            // Do not override a manual hotbar change.
            if (mc.player.getInventory().selected != maceSelectedSlot) {
                maceSwapActive = false;
                maceOriginalSlot = -1;
                maceSelectedSlot = -1;
                maceRestoreDelayTicks = -1;
            } else if (mc.player.fallDistance > 0.1f) {
                maceRestoreDelayTicks = -1;
            } else {
                // Wait 10 client ticks (~500 ms) after landing before restoring.
                if (maceRestoreDelayTicks < 0) maceRestoreDelayTicks = 10;
                if (maceRestoreDelayTicks-- <= 0) {
                    if (maceOriginalSlot >= 0 && maceOriginalSlot < 9) {
                        mc.player.getInventory().selected = maceOriginalSlot;
                    }
                    maceSwapActive = false;
                    maceOriginalSlot = -1;
                    maceSelectedSlot = -1;
                    maceRestoreDelayTicks = -1;
                }
            }
        }

        boolean enabled = isEnabled("Auto Weapon Switch") || isEnabled("Shield Breaker");
        if (!enabled || !(mc.hitResult instanceof EntityHitResult hit)
                || !(hit.getEntity() instanceof LivingEntity target)) return;

        int wanted = -1;
        if ((isEnabled("Shield Breaker") || isEnabled("Auto Weapon Switch"))
                && target.isBlocking()) {
            wanted = findHotbarItem(mc, Items.NETHERITE_AXE, Items.DIAMOND_AXE,
                    Items.IRON_AXE, Items.STONE_AXE, Items.WOODEN_AXE);
        } else if (isEnabled("Auto Weapon Switch") && mc.player.fallDistance > 1.5f) {
            wanted = findHotbarItem(mc, Items.MACE);
            if (wanted >= 0 && wanted != mc.player.getInventory().selected && !maceSwapActive) {
                maceOriginalSlot = mc.player.getInventory().selected;
                maceSelectedSlot = wanted;
                maceSwapActive = true;
            }
        }
        if (wanted >= 0) mc.player.getInventory().selected = wanted;
    }

    private static int findHotbarItem(Minecraft mc, net.minecraft.world.item.Item... items) {
        for (int slot = 0; slot < 9; slot++) {
            ItemStack stack = mc.player.getInventory().getItem(slot);
            for (net.minecraft.world.item.Item item : items) {
                if (stack.is(item)) return slot;
            }
        }
        return -1;
    }

    public static void toggleTrainingDummy(boolean enabled) {
        Minecraft mc = Minecraft.getInstance();
        if (mc.player == null || mc.player.connection == null) return;
        if (enabled) {
            mc.player.connection.sendCommand("summon minecraft:armor_stand ^ ^ ^2 {NoGravity:1b,ShowArms:1b,CustomName:'{\"text\":\"ASTRA Dummy\"}',CustomNameVisible:1b}");
        } else {
            mc.player.connection.sendCommand("kill @e[type=minecraft:armor_stand,name=\"ASTRA Dummy\",sort=nearest,limit=1]");
        }
    }

    public static void notifyToggle(Module module) {
        Minecraft mc = Minecraft.getInstance();
        if (mc.player == null || mc.gui == null) return;
        boolean notificationsEnabled = isEnabled("Notifications") || module.name().equals("Notifications");
        if (!notificationsEnabled) return;
        mc.gui.setOverlayMessage(Component.literal("[ASTRA] " + module.name()
                + (module.enabled() ? " enabled" : " disabled")), false);
    }
'''
if "private static void tryAutoWeaponSwitch" not in m:
    insert_at = "    private static boolean tryAutoTotem(Minecraft mc) {"
    if insert_at not in m: raise SystemExit("Could not find helper insertion anchor.")
    m = m.replace(insert_at, helper + "\n" + insert_at, 1)
manager.write_text(m, encoding="utf-8")

# Make both menu toggles and existing keybind toggles emit the same status message.
module_file = root / "module/Module.java"
mod = module_file.read_text(encoding="utf-8")
mod = mod.replace("package dev.astra.client.module;\n",
                  "package dev.astra.client.module;\n\n"
                  "import net.minecraft.client.Minecraft;\n")
toggle_pattern = r"public\s+void\s+toggle\s*\(\s*\)\s*\{[^}]*\}"
toggle_replacement = ("public void toggle() {\n"
                      "        this.enabled = !this.enabled;\n"
                      "        ModuleManager.notifyToggle(this);\n"
                      "        if (this.name().equals(\"Training Dummy\")) {\n"
                      "            ModuleManager.toggleTrainingDummy(this.enabled());\n"
                      "        }\n"
                      "    }")
mod, count = re.subn(toggle_pattern, toggle_replacement, mod, count=1)
if count != 1:
    raise SystemExit("Could not safely patch Module.toggle() for notifications.")
module_file.write_text(mod, encoding="utf-8")


# Replace the old GUI entirely with a compact, flat vanilla-rendered interface.
gui.write_text(r'''package dev.astra.client.gui;

import dev.astra.client.module.Module;
import dev.astra.client.module.ModuleCategory;
import dev.astra.client.module.ModuleManager;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.network.chat.Component;
import org.lwjgl.glfw.GLFW;

import java.util.List;

public final class ClickGuiScreen extends Screen {
    private static final int PURPLE = 0xFFB36CFF;
    private static final int BG = 0xFF101016;
    private static final int SIDE = 0xFF0A0A0F;
    private static final int ROW = 0xFF191922;
    private static final int ROW_ON = 0xFF261A32;
    private static final int WHITE = 0xFFF4F0FA;
    private static final int GREY = 0xFFAAA5B4;

    private ModuleCategory selected = ModuleCategory.COMBAT;
    private int panelX, panelY;
    private static final int PANEL_W = 420;
    private static final int PANEL_H = 292;
    private boolean waitingForKey;
    private Module bindingModule;

    public ClickGuiScreen() {
        super(Component.literal("ASTRA"));
    }

    // Explicitly suppress the vanilla screen background pass, which applies blur.
    @Override
    public void renderBackground(GuiGraphics graphics, int mouseX, int mouseY, float partialTick) {
        // ASTRA draws its own opaque panel; do not blur the world behind it.
    }

    @Override
    public boolean isPauseScreen() {
        return false;
    }

    @Override
    public void render(GuiGraphics g, int mouseX, int mouseY, float partialTick) {
        panelX = (width - PANEL_W) / 2;
        panelY = (height - PANEL_H) / 2;

        // Flat, opaque surfaces only: no blur, gradients, glow, or scaled text.
        g.fill(0, 0, width, height, 0x90000000);
        g.fill(panelX, panelY, panelX + PANEL_W, panelY + PANEL_H, BG);
        g.fill(panelX, panelY, panelX + PANEL_W, panelY + 2, PURPLE);
        g.fill(panelX, panelY + 35, panelX + PANEL_W, panelY + 36, 0xFF30263A);

        g.drawString(font, "ASTRA", panelX + 13, panelY + 13, PURPLE, false);
        g.drawString(font, "0.2.3.0  /  CLIENT", panelX + 65, panelY + 13, GREY, false);
        g.drawString(font, "RIGHT SHIFT  ·  CLOSE", panelX + PANEL_W - 133,
                panelY + 13, GREY, false);

        int sideX = panelX + 8;
        int sideY = panelY + 44;
        g.fill(sideX, sideY, sideX + 105, panelY + PANEL_H - 9, SIDE);

        ModuleCategory[] categories = ModuleCategory.values();
        for (int i = 0; i < categories.length; i++) {
            ModuleCategory category = categories[i];
            int y = sideY + i * 31;
            boolean active = selected == category;
            if (active) {
                g.fill(sideX + 5, y, sideX + 99, y + 25, 0xFF2A1D36);
                g.fill(sideX + 5, y, sideX + 7, y + 25, PURPLE);
            }
            g.drawString(font, category.displayName(), sideX + 13, y + 9,
                    active ? WHITE : GREY, false);
        }

        int contentX = panelX + 126;
        int contentRight = panelX + PANEL_W - 12;
        int headingY = panelY + 48;
        g.drawString(font, selected.displayName().toUpperCase(), contentX,
                headingY, WHITE, false);
        g.drawString(font, "MODULES  /  CLICK TO TOGGLE", contentX,
                headingY + 14, GREY, false);

        List<Module> modules = ModuleManager.byCategory(selected);
        int rowY = headingY + 34;
        for (int i = 0; i < modules.size(); i++) {
            Module module = modules.get(i);
            int y = rowY + i * 25;
            if (y + 21 > panelY + PANEL_H - 28) break;

            g.fill(contentX, y, contentRight, y + 21,
                    module.enabled() ? ROW_ON : ROW);
            g.drawString(font, module.name(), contentX + 8, y + 7,
                    module.enabled() ? WHITE : GREY, false);

            String bind;
            if (waitingForKey && bindingModule == module) {
                bind = "PRESS KEY";
            } else if (module.keyCode() < 0) {
                bind = "NONE";
            } else {
                String key = GLFW.glfwGetKeyName(module.keyCode(), 0);
                bind = key == null ? "KEY " + module.keyCode() : key.toUpperCase();
            }
            g.drawString(font, bind, contentRight - 72, y + 7, PURPLE, false);
            g.fill(contentRight - 12, y + 6, contentRight - 6, y + 15,
                    module.enabled() ? PURPLE : 0xFF514B59);
        }

        if (waitingForKey) {
            g.fill(panelX + 126, panelY + PANEL_H - 23,
                    panelX + PANEL_W - 12, panelY + PANEL_H - 9, 0xFF2A1D36);
            g.drawString(font, "PRESS A KEY  ·  ESC TO CANCEL",
                    panelX + 132, panelY + PANEL_H - 19, WHITE, false);
        } else {
            g.drawString(font, "MODULES: " + ModuleManager.all().size(),
                    contentX, panelY + PANEL_H - 19, GREY, false);
        }
        super.render(g, mouseX, mouseY, partialTick);
    }

    @Override
    public boolean mouseClicked(double mouseX, double mouseY, int button) {
        if (button != 0) return super.mouseClicked(mouseX, mouseY, button);

        int sideX = panelX + 8;
        int sideY = panelY + 44;
        for (int i = 0; i < ModuleCategory.values().length; i++) {
            int y = sideY + i * 31;
            if (inside(mouseX, mouseY, sideX + 5, y, sideX + 99, y + 25)) {
                selected = ModuleCategory.values()[i];
                return true;
            }
        }

        int contentX = panelX + 126;
        int right = panelX + PANEL_W - 12;
        int rowY = panelY + 48 + 34;
        List<Module> modules = ModuleManager.byCategory(selected);
        for (int i = 0; i < modules.size(); i++) {
            Module module = modules.get(i);
            int y = rowY + i * 25;
            if (y + 21 > panelY + PANEL_H - 28) break;
            if (inside(mouseX, mouseY, contentX, y, right - 82, y + 21)) {
                module.toggle();
                ModuleManager.saveConfig();
                return true;
            }
            if (inside(mouseX, mouseY, right - 80, y, right, y + 21)) {
                waitingForKey = true;
                bindingModule = module;
                return true;
            }
        }
        return super.mouseClicked(mouseX, mouseY, button);
    }

    @Override
    public boolean keyPressed(int keyCode, int scanCode, int modifiers) {
        if (waitingForKey && bindingModule != null) {
            if (keyCode == GLFW.GLFW_KEY_ESCAPE) {
                waitingForKey = false;
                bindingModule = null;
                return true;
            }
            bindingModule.setKeyCode(keyCode == GLFW.GLFW_KEY_BACKSPACE ? -1 : keyCode);
            ModuleManager.saveConfig();
            waitingForKey = false;
            bindingModule = null;
            return true;
        }
        if (keyCode == GLFW.GLFW_KEY_ESCAPE || keyCode == GLFW.GLFW_KEY_RIGHT_SHIFT) {
            onClose();
            return true;
        }
        return super.keyPressed(keyCode, scanCode, modifiers);
    }

    private static boolean inside(double x, double y, int left, int top,
                                  int right, int bottom) {
        return x >= left && x <= right && y >= top && y <= bottom;
    }
}
''', encoding="utf-8")

props = Path("gradle.properties")
p = props.read_text(encoding="utf-8").replace("mod_version=0.2.2.2", "mod_version=0.2.3.0")
props.write_text(p, encoding="utf-8")
