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
    '        add("Training Dummy", "Spawn a durable practice zombie (requires commands)", ModuleCategory.MISC);\n',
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
m = m.replace(tick_anchor, tick_anchor + '        tryAutoWeaponSwitch(mc);\n', 1)
helper = r'''
    private static void tryAutoWeaponSwitch(Minecraft mc) {
        // Restore only after the fall ends, and only if the player has not manually
        // changed away from the mace slot in the meantime.
        if (maceSwapActive) {
            if (mc.player.getInventory().selected != maceSelectedSlot) {
                maceSwapActive = false;
                maceOriginalSlot = -1;
                maceSelectedSlot = -1;
                maceRestoreDelayTicks = -1;
            } else if (!mc.player.onGround()) {
                maceRestoreDelayTicks = -1;
            } else {
                if (maceRestoreDelayTicks < 0) maceRestoreDelayTicks = 10;
                if (--maceRestoreDelayTicks <= 0) {
                    if (maceOriginalSlot >= 0 && maceOriginalSlot < 9) {
                        mc.player.getInventory().selected = maceOriginalSlot;
                    }
                    maceSwapActive = false;
                    maceOriginalSlot = -1;
                    maceSelectedSlot = -1;
                    maceRestoreDelayTicks = -1;
                }
            }
            if (maceSwapActive) return;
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
            mc.player.connection.sendCommand("summon minecraft:zombie ^ ^ ^2 {NoAI:1b,PersistenceRequired:1b,Health:100.0f,attributes:[{id:\"minecraft:generic.max_health\",base:100.0d}],CustomName:'{\"text\":\"ASTRA Dummy\"}',CustomNameVisible:1b}");
        } else {
            mc.player.connection.sendCommand("kill @e[type=minecraft:zombie,name=\"ASTRA Dummy\",sort=nearest,limit=1]");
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


# ASTRA 0.2.3 feature pass: Gamma 1000, Totem Counter and Attack Range Indicator.
manager = root / "module/ModuleManager.java"
m = manager.read_text(encoding="utf-8")
m = m.replace(
    '        add("Attack Indicator", "Attack readiness HUD (planned)", ModuleCategory.COMBAT);\n',
    '        add("Attack Indicator", "Attack range circle; green when a player is in range", ModuleCategory.COMBAT);\n'
    '        add("Totem Counter", "Shows the visible totem count", ModuleCategory.COMBAT);\n'
)
m = m.replace(
    '        add("Gamma", "Brightens the game while enabled", ModuleCategory.RENDER);\n',
    '        add("Gamma", "Brightens the game while enabled", ModuleCategory.RENDER);\n'
    '        add("Gamma 1000", "Extreme brightness test mode", ModuleCategory.RENDER);\n'
)
m = m.replace(
    '    private static boolean gammaCaptured;\n',
    '    private static boolean gammaCaptured;\n'
    '    private static int totemCounterCooldown;\n'
)
m = m.replace(
    '            if (isEnabled("Gamma")) {\n',
    '            if (isEnabled("Gamma") || isEnabled("Gamma 1000")) {\n'
)
m = m.replace(
    '                mc.options.gamma().set(1.0);\n',
    '                mc.options.gamma().set(isEnabled("Gamma 1000") ? 1000.0 : 1.0);\n'
)
m = m.replace(
    '        tryAutoWeaponSwitch(mc);\n',
    '        tryAutoWeaponSwitch(mc);\n'
    '        if (isEnabled("Totem Counter") && totemCounterCooldown-- <= 0) {\n'
    '            int totems = 0;\n'
    '            for (int slot = 0; slot < mc.player.getInventory().getContainerSize(); slot++) {\n'
    '                ItemStack stack = mc.player.getInventory().getItem(slot);\n'
    '                if (stack.is(Items.TOTEM_OF_UNDYING)) totems += stack.getCount();\n'
    '            }\n'
    '            if (mc.player.getOffhandItem().is(Items.TOTEM_OF_UNDYING)) {\n'
    '                totems += mc.player.getOffhandItem().getCount();\n'
    '            }\n'
    '            mc.gui.setOverlayMessage(Component.literal("ASTRA  |  Totems: " + totems), false);\n'
    '            totemCounterCooldown = 20;\n'
    '        } else if (!isEnabled("Totem Counter")) {\n'
    '            totemCounterCooldown = 0;\n'
    '        }\n'
)
m = m.replace(
    '    private static boolean isEnabled(String name) {\n',
    '    public static boolean isEnabled(String name) {\n'
)
if 'add("Gamma 1000"' not in m or 'add("Totem Counter"' not in m or 'add("Attack Indicator"' not in m:
    raise SystemExit("Could not register the new ASTRA modules.")
if 'mc.options.gamma().set(isEnabled("Gamma 1000") ? 1000.0 : 1.0);' not in m:
    raise SystemExit("Could not apply Gamma 1000 behavior.")
manager.write_text(m, encoding="utf-8")

renderer = root / "render/AttackRangeRenderer.java"
renderer.parent.mkdir(parents=True, exist_ok=True)
renderer.write_text(r"""package dev.astra.client.render;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.phys.Vec3;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.client.event.RenderLevelStageEvent;

@EventBusSubscriber(modid = "astra", value = Dist.CLIENT)
public final class AttackRangeRenderer {
    private static final double RADIUS = 3.0;
    private static final int SEGMENTS = 96;

    private AttackRangeRenderer() {}

    @SubscribeEvent
    public static void onRenderLevel(RenderLevelStageEvent event) {
        if (event.getStage() != RenderLevelStageEvent.Stage.AFTER_TRANSLUCENT_BLOCKS) return;
        Minecraft mc = Minecraft.getInstance();
        if (mc.player == null || mc.level == null
                || !dev.astra.client.module.ModuleManager.isEnabled("Attack Indicator")) return;

        boolean playerInRange = false;
        for (Player other : mc.level.players()) {
            if (other != mc.player && !other.isSpectator() && other.isAlive()
                    && mc.player.distanceToSqr(other) <= RADIUS * RADIUS) {
                playerInRange = true;
                break;
            }
        }

        PoseStack poseStack = event.getPoseStack();
        Vec3 camera = event.getCamera().getPosition();
        poseStack.pushPose();
        poseStack.translate(-camera.x, -camera.y, -camera.z);

        VertexConsumer lines = mc.renderBuffers().bufferSource().getBuffer(RenderType.lines());
        PoseStack.Pose pose = poseStack.last();
        double centerX = mc.player.getX();
        double centerZ = mc.player.getZ();
        double y = mc.player.getY() + 0.035;
        float red = playerInRange ? 0.15f : 0.70f;
        float green = playerInRange ? 1.0f : 0.35f;
        float blue = playerInRange ? 0.20f : 0.95f;

        for (int i = 0; i < SEGMENTS; i++) {
            double a1 = Math.PI * 2.0 * i / SEGMENTS;
            double a2 = Math.PI * 2.0 * (i + 1) / SEGMENTS;
            float x1 = (float) (centerX + Math.cos(a1) * RADIUS);
            float z1 = (float) (centerZ + Math.sin(a1) * RADIUS);
            float x2 = (float) (centerX + Math.cos(a2) * RADIUS);
            float z2 = (float) (centerZ + Math.sin(a2) * RADIUS);
            lines.addVertex(pose, x1, (float) y, z1).setColor(red, green, blue, 0.95f)
                    .setNormal(pose, 0.0f, 1.0f, 0.0f);
            lines.addVertex(pose, x2, (float) y, z2).setColor(red, green, blue, 0.95f)
                    .setNormal(pose, 0.0f, 1.0f, 0.0f);
        }

        mc.renderBuffers().bufferSource().endBatch(RenderType.lines());
        poseStack.popPose();
    }
}
""", encoding="utf-8")


# Align the packaged and in-GUI version with this feature pass.
props = Path("gradle.properties")
pv = props.read_text(encoding="utf-8").replace("mod_version=0.2.3.2", "mod_version=0.2.3.3")
props.write_text(pv, encoding="utf-8")
gui = root / "gui/ClickGuiScreen.java"
gv = gui.read_text(encoding="utf-8").replace("0.2.3.0  /  CLIENT", "0.2.3.3  /  CLIENT")
gui.write_text(gv, encoding="utf-8")


# ASTRA 0.2.3.4: add a compact Target HUD and live Keystrokes display.
manager = root / "module/ModuleManager.java"
m = manager.read_text(encoding="utf-8")
m = m.replace(
    '        add("Gamma 1000", "Extreme brightness test mode", ModuleCategory.RENDER);\\n',
    '        add("Gamma 1000", "Extreme brightness test mode", ModuleCategory.RENDER);\\n'
    '        add("Target HUD", "Shows the visible target health and armor", ModuleCategory.HUD);\\n'
    '        add("Keystrokes", "Displays live movement and jump keys", ModuleCategory.HUD);\\n'
)
# The range indicator used a guessed fixed radius, not the held weapon/server reach.
m = m.replace(
    '        add("Attack Indicator", "Attack range circle; green when a player is in range", ModuleCategory.COMBAT);\\n',
    ''
)
# Count the main inventory/hotbar once, then add offhand separately.
m = m.replace(
    '            for (int slot = 0; slot < mc.player.getInventory().getContainerSize(); slot++) {\\n',
    '            for (int slot = 0; slot < 36; slot++) {\\n'
)
if 'add("Target HUD"' not in m or 'add("Keystrokes"' not in m:
    raise SystemExit("Could not register Target HUD and Keystrokes.")
manager.write_text(m, encoding="utf-8")

hud = root / "render/AstraHudRenderer.java"
hud.parent.mkdir(parents=True, exist_ok=True)
hud.write_text("""package dev.astra.client.render;

import dev.astra.client.module.ModuleManager;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.phys.EntityHitResult;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.client.event.RenderGuiEvent;
import org.lwjgl.glfw.GLFW;

@EventBusSubscriber(modid = "astra", value = Dist.CLIENT)
public final class AstraHudRenderer {
    private AstraHudRenderer() {}

    @SubscribeEvent
    public static void onGui(RenderGuiEvent.Post event) {
        Minecraft mc = Minecraft.getInstance();
        if (mc.player == null || mc.level == null) return;
        GuiGraphics g = event.getGuiGraphics();
        int y = 8;

        if (ModuleManager.isEnabled("Target HUD")
                && mc.hitResult instanceof EntityHitResult hit
                && hit.getEntity() instanceof LivingEntity target
                && target.isAlive()) {
            int x = 8;
            int w = 132;
            int h = 42;
            g.fill(x, y, x + w, y + h, 0xD9101018);
            g.fill(x, y, x + 2, y + h, 0xFFB36CFF);
            String name = target.getName().getString();
            if (name.length() > 18) name = name.substring(0, 18);
            g.drawString(mc.font, name, x + 8, y + 6, 0xFFFFFFFF, false);
            float health = Math.max(0.0f, target.getHealth());
            float maxHealth = Math.max(1.0f, target.getMaxHealth());
            g.drawString(mc.font, "HP: " + (int) health + "/" + (int) maxHealth,
                    x + 8, y + 19, 0xFFFF7777, false);
            g.drawString(mc.font, "Armor: " + target.getArmorValue(),
                    x + 8, y + 30, 0xFFB8B8FF, false);
            int barW = (int) (116.0f * Math.min(1.0f, health / maxHealth));
            g.fill(x + 8, y + 39, x + 124, y + 41, 0xFF49333A);
            g.fill(x + 8, y + 39, x + 8 + barW, y + 41, 0xFF55D477);
            y += h + 6;
        }

        if (ModuleManager.isEnabled("Keystrokes")) {
            long window = mc.getWindow().getWindow();
            drawKey(g, mc, "W", GLFW.GLFW_KEY_W, 8, y, window);
            drawKey(g, mc, "A", GLFW.GLFW_KEY_A, 8, y + 22, window);
            drawKey(g, mc, "S", GLFW.GLFW_KEY_S, 30, y + 22, window);
            drawKey(g, mc, "D", GLFW.GLFW_KEY_D, 52, y + 22, window);
            drawKey(g, mc, "JUMP", GLFW.GLFW_KEY_SPACE, 8, y + 44, window, 66);
        }
    }

    private static void drawKey(GuiGraphics g, Minecraft mc, String label,
                                int key, int x, int y, long window) {
        drawKey(g, mc, label, key, x, y, window, 20);
    }

    private static void drawKey(GuiGraphics g, Minecraft mc, String label,
                                int key, int x, int y, long window, int width) {
        boolean down = GLFW.glfwGetKey(window, key) == GLFW.GLFW_PRESS;
        g.fill(x, y, x + width, y + 20, down ? 0xFF6C3D91 : 0xD9101018);
        g.drawCenteredString(mc.font, label, x + width / 2, y + 6, 0xFFFFFFFF);
    }
}
''', encoding="utf-8")

props = Path("gradle.properties")
pv = props.read_text(encoding="utf-8").replace("mod_version=0.2.3.3", "mod_version=0.2.3.4")
props.write_text(pv, encoding="utf-8")
gui = root / "gui/ClickGuiScreen.java"
gv = gui.read_text(encoding="utf-8").replace("0.2.3.3  /  CLIENT", "0.2.3.4  /  CLIENT")
gui.write_text(gv, encoding="utf-8")


# ASTRA Aim Assist: gentle client-side camera correction, players preferred over mobs.
manager = root / "module/ModuleManager.java"
m = manager.read_text(encoding="utf-8")
if '        add("Aim Assist"' not in m:
    m = m.replace(
        '        add("Auto Weapon Switch", "Switches to axe/mace for combat situations", ModuleCategory.COMBAT);\\n',
        '        add("Auto Weapon Switch", "Switches to axe/mace for combat situations", ModuleCategory.COMBAT);\\n'
        '        add("Aim Assist", "Gentle aim correction; players prioritized over mobs", ModuleCategory.COMBAT);\\n'
    )
if 'add("Aim Assist"' not in m:
    # Insert beside the other combat modules if source description differs.
    marker = '        add("Shield Breaker",'
    pos = m.find(marker)
    if pos >= 0:
        m = m[:pos] + '        add("Aim Assist", "Gentle aim correction; players prioritized over mobs", ModuleCategory.COMBAT);\\n' + m[pos:]
if 'add("Aim Assist"' not in m:
    raise SystemExit("Could not register Aim Assist module.")

if 'tryAimAssist(mc);' not in m:
    if 'tryAutoWeaponSwitch(mc);' in m:
        m = m.replace('tryAutoWeaponSwitch(mc);',
                      'tryAutoWeaponSwitch(mc);\\n        tryAimAssist(mc);', 1)
    else:
        tick_marker = '        if (mc.player == null || mc.level == null || mc.gameMode == null) return;'
        if tick_marker in m:
            m = m.replace(tick_marker, tick_marker + '\\n        tryAimAssist(mc);', 1)
if 'tryAimAssist(mc);' not in m:
    raise SystemExit("Could not add Aim Assist tick hook.")

aim = r"""
    private static void tryAimAssist(Minecraft mc) {
        if (!isEnabled("Aim Assist") || mc.player == null || mc.level == null) return;
        // Toggle is controlled by the module keybind; never attacks automatically.

        net.minecraft.world.entity.LivingEntity target = null;
        double best = 6.0 * 6.0;

        // Players are always considered first.
        for (net.minecraft.world.entity.player.Player candidate :
                mc.level.getEntitiesOfClass(net.minecraft.world.entity.player.Player.class,
                        mc.player.getBoundingBox().inflate(6.0),
                        p -> p != mc.player && p.isAlive() && !p.isSpectator())) {
            double d = mc.player.distanceToSqr(candidate);
            if (d < best && withinAimFov(mc, candidate, 35.0f)) {
                target = candidate;
                best = d;
            }
        }

        // If no player is eligible, allow nearby hostile/passive mobs.
        if (target == null) {
            for (net.minecraft.world.entity.LivingEntity candidate :
                    mc.level.getEntitiesOfClass(net.minecraft.world.entity.LivingEntity.class,
                            mc.player.getBoundingBox().inflate(6.0),
                            e -> e != mc.player && e.isAlive()
                                    && !(e instanceof net.minecraft.world.entity.player.Player))) {
                double d = mc.player.distanceToSqr(candidate);
                if (d < best && withinAimFov(mc, candidate, 35.0f)) {
                    target = candidate;
                    best = d;
                }
            }
        }
        if (target == null) return;

        net.minecraft.world.phys.Vec3 delta =
                target.getEyePosition().subtract(mc.player.getEyePosition());
        double horizontal = Math.sqrt(delta.x * delta.x + delta.z * delta.z);
        float wantedYaw = (float) (Math.toDegrees(Math.atan2(delta.z, delta.x)) - 90.0);
        float wantedPitch = (float) -Math.toDegrees(Math.atan2(delta.y, horizontal));
        float yawDelta = net.minecraft.util.Mth.wrapDegrees(wantedYaw - mc.player.getYRot());
        float pitchDelta = wantedPitch - mc.player.getXRot();

        // Subtle interpolation, with a small per-tick cap to avoid snapping.
        float speed = 0.18f;
        mc.player.setYRot(mc.player.getYRot() + net.minecraft.util.Mth.clamp(yawDelta * speed, -7.0f, 7.0f));
        mc.player.setXRot(net.minecraft.util.Mth.clamp(
                mc.player.getXRot() + net.minecraft.util.Mth.clamp(pitchDelta * speed, -5.0f, 5.0f),
                -90.0f, 90.0f));
        mc.player.setYHeadRot(mc.player.getYRot());
    }

    private static boolean withinAimFov(Minecraft mc,
            net.minecraft.world.entity.LivingEntity target, float maxAngle) {
        net.minecraft.world.phys.Vec3 to = target.getEyePosition()
                .subtract(mc.player.getEyePosition()).normalize();
        double dot = mc.player.getLookAngle().dot(to);
        return dot >= Math.cos(Math.toRadians(maxAngle));
    }

"""
if 'private static void tryAimAssist(' not in m:
    anchor = '    private static void tryAutoWeaponSwitch(Minecraft mc) {'
    if anchor not in m:
        raise SystemExit("Could not find helper insertion point for Aim Assist.")
    m = m.replace(anchor, aim + anchor, 1)
manager.write_text(m, encoding="utf-8")
