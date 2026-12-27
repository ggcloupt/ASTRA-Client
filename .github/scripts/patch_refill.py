from pathlib import Path

source = Path("src/main/java/dev/astra/client/module/ModuleManager.java")
text = source.read_text(encoding="utf-8")

old = """        // Menu slots 36..44 are hotbar slots; source slots 9..35 are main inventory.
        for (int hotbarMenuSlot = 36; hotbarMenuSlot <= 44; hotbarMenuSlot++) {
            ItemStack hotbarStack = player.inventoryMenu.getSlot(hotbarMenuSlot).getItem();
            if (hotbarStack.isEmpty() || hotbarStack.getCount() > lowStackThreshold) continue;

            for (int sourceSlot = 9; sourceSlot <= 35; sourceSlot++) {
                ItemStack source = player.inventoryMenu.getSlot(sourceSlot).getItem();
                if (!source.isEmpty() && ItemStack.isSameItemSameComponents(hotbarStack, source)) {
                    // QUICK_MOVE lets vanilla merge the matching stack into the hotbar stack.
                    mc.gameMode.handleInventoryMouseClick(
                            player.inventoryMenu.containerId, sourceSlot, 0, ClickType.QUICK_MOVE, player);
                    return true;
                }
            }
        }
"""
new = """        // Only refill the currently selected hotbar slot.
        int selectedHotbarMenuSlot = 36 + player.getInventory().selected;
        ItemStack hotbarStack = player.inventoryMenu.getSlot(selectedHotbarMenuSlot).getItem();
        if (hotbarStack.isEmpty() || hotbarStack.getCount() > lowStackThreshold) return false;

        // Main inventory menu slots are 9..35.
        for (int sourceSlot = 9; sourceSlot <= 35; sourceSlot++) {
            ItemStack source = player.inventoryMenu.getSlot(sourceSlot).getItem();
            if (!source.isEmpty() && ItemStack.isSameItemSameComponents(hotbarStack, source)) {
                // QUICK_MOVE lets vanilla merge the matching stack into the selected hotbar stack.
                mc.gameMode.handleInventoryMouseClick(
                        player.inventoryMenu.containerId, sourceSlot, 0, ClickType.QUICK_MOVE, player);
                return true;
            }
        }
"""
if old not in text:
    raise SystemExit("Expected Auto Refill code block not found; refusing to patch.")
source.write_text(text.replace(old, new), encoding="utf-8")

props = Path("gradle.properties")
ptext = props.read_text(encoding="utf-8").replace("mod_version=0.2.0", "mod_version=0.2.1")
props.write_text(ptext, encoding="utf-8")
