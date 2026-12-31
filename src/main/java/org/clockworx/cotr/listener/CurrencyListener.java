package org.clockworx.cotr.listener;

import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.block.Action;
import org.bukkit.event.inventory.CraftItemEvent;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.event.inventory.InventoryCreativeEvent;
import org.bukkit.event.inventory.InventoryOpenEvent;
import org.bukkit.event.inventory.PrepareItemCraftEvent;
import org.bukkit.inventory.Recipe;
import org.bukkit.inventory.ShapelessRecipe;
import org.bukkit.event.player.PlayerInteractEvent;
import org.bukkit.event.player.PlayerJoinEvent;
import org.bukkit.inventory.EquipmentSlot;
import org.bukkit.inventory.ItemStack;
import org.clockworx.cotr.CoinOfTheRealmPlugin;
import org.clockworx.cotr.item.CoinBagItem;
import org.clockworx.cotr.item.CoinItem;
import org.clockworx.cotr.item.CoinPurseItem;
import org.clockworx.cotr.item.CurrencyItems;
import org.clockworx.cotr.item.PurseMath;
import org.clockworx.cotr.item.PurseRecipe;

/**
 * CurrencyListener - Right-click purse use, craft guards, and clone cleanup.
 *
 * Right-clicking a purse reports its contents. Shift-right-click deposits every
 * loose coin and bag that fits. Creative clones and edited purses are rewritten
 * as empty purses when their signature or ledger nonce does not match.
 */
public class CurrencyListener implements Listener {

    /**
     * Right-click a held purse to inspect it, or sneak-right-click to deposit
     * all coins and bags that fit.
     *
     * @param event interact event
     */
    @EventHandler(priority = EventPriority.HIGH)
    public void onPurseInteract(PlayerInteractEvent event) {
        if (event.getHand() != EquipmentSlot.HAND) {
            return;
        }
        Action action = event.getAction();
        if (action != Action.RIGHT_CLICK_AIR && action != Action.RIGHT_CLICK_BLOCK) {
            return;
        }
        Player player = event.getPlayer();
        ItemStack hand = player.getInventory().getItemInMainHand();
        if (!CoinPurseItem.isPurse(hand)) {
            return;
        }
        CoinOfTheRealmPlugin plugin = CoinOfTheRealmPlugin.getInstance();
        if (plugin == null || !plugin.getConfigManager().getPurseConfig().isEnabled()) {
            return;
        }
        if (!player.hasPermission("cotr.command.purse")) {
            return;
        }

        event.setCancelled(true);
        CoinPurseItem.invalidateIfForged(hand);
        CoinPurseItem.PurseState state = CoinPurseItem.readAuthentic(hand);
        if (state == null) {
            player.sendMessage(Component.text("This purse is not authentic and was emptied.", NamedTextColor.RED));
            player.getInventory().setItemInMainHand(hand);
            return;
        }

        if (player.isSneaking()) {
            depositAllIntoHeldPurse(player, hand, state);
            return;
        }

        int cap = plugin.getConfigManager().getPurseConfig().getCap();
        player.sendMessage(Component.text("Coin Purse: " + state.amount() + " / " + cap + " coins", NamedTextColor.GOLD));
        player.sendMessage(Component.text("Sneak-right-click to deposit coins and bags. Use /cotr purse deposit|withdraw.", NamedTextColor.GRAY));
    }

    /**
     * Prevents coins, bags, or purses from being consumed as recipe ingredients.
     *
     * @param event craft prepare event
     */
    @EventHandler(priority = EventPriority.HIGH)
    public void onPrepareCraft(PrepareItemCraftEvent event) {
        for (ItemStack ingredient : event.getInventory().getMatrix()) {
            if (ingredient == null) {
                continue;
            }
            if (CoinItem.isCoin(ingredient) || CoinBagItem.isBag(ingredient) || CoinPurseItem.isPurse(ingredient)) {
                event.getInventory().setResult(null);
                return;
            }
        }
    }

    /**
     * Creative clone of a purse must not mint coins. The cloned stack is
     * replaced with a newly issued empty purse.
     *
     * @param event creative inventory event
     */
    @EventHandler(priority = EventPriority.HIGH)
    public void onCreativeClone(InventoryCreativeEvent event) {
        // Do not rewrite the creative cursor here: admins must still be able to
        // pick up a real purse. Duplicate ids and bad signatures are cleaned up
        // on the next inventory scan.
        if (event.getWhoClicked() instanceof Player player) {
            pluginSanitizeLater(player);
        }
    }

    @EventHandler(priority = EventPriority.MONITOR)
    public void onInventoryClick(InventoryClickEvent event) {
        if (event.getWhoClicked() instanceof Player player) {
            pluginSanitizeLater(player);
        }
    }

    @EventHandler
    public void onInventoryOpen(InventoryOpenEvent event) {
        if (event.getPlayer() instanceof Player player) {
            sanitizePlayer(player);
        }
    }

    @EventHandler
    public void onJoin(PlayerJoinEvent event) {
        sanitizePlayer(event.getPlayer());
    }

    private void depositAllIntoHeldPurse(Player player, ItemStack purse, CoinPurseItem.PurseState state) {
        CoinOfTheRealmPlugin plugin = CoinOfTheRealmPlugin.getInstance();
        int cap = plugin.getConfigManager().getPurseConfig().getCap();
        int bagValue = plugin.getConfigManager().getBagConfig().getValue();
        int space = cap - state.amount();
        if (space <= 0) {
            player.sendMessage(Component.text("Your purse is full.", NamedTextColor.YELLOW));
            return;
        }

        int available = CurrencyItems.countLooseCoins(player)
                + CurrencyItems.countBags(player) * bagValue;
        int want = Math.min(space, available);
        if (want <= 0) {
            player.sendMessage(Component.text("You have no coins or bags to deposit.", NamedTextColor.YELLOW));
            return;
        }

        // Take coins first, then bags. Bags that overshoot the remaining space
        // are broken and the unused coins returned. Other purses are left alone.
        int remaining = want;
        remaining = CurrencyItems.removeLooseCoins(player, remaining);
        if (remaining > 0) {
            remaining = CurrencyItems.removeBagValue(player, remaining);
        }
        int deposited = want - remaining;
        PurseMath.Result result = PurseMath.deposit(state.amount(), deposited, cap);
        CoinPurseItem.setAmount(purse, result.newAmount());
        player.getInventory().setItemInMainHand(purse);
        player.sendMessage(Component.text("Deposited " + result.moved() + " coins. Purse: "
                + result.newAmount() + " / " + cap, NamedTextColor.GREEN));
    }

    /**
     * Each crafted purse must receive its own ledger id. The recipe result is
     * a single preview purse, so crafted copies of that id are replaced.
     *
     * @param event craft event
     */
    @EventHandler(priority = EventPriority.HIGH, ignoreCancelled = true)
    public void onCraftPurse(CraftItemEvent event) {
        Recipe recipe = event.getRecipe();
        CoinOfTheRealmPlugin plugin = CoinOfTheRealmPlugin.getInstance();
        if (plugin == null || !(recipe instanceof ShapelessRecipe shapeless)) {
            return;
        }
        if (!shapeless.getKey().equals(PurseRecipe.key(plugin))) {
            return;
        }
        if (!(event.getWhoClicked() instanceof Player player)) {
            return;
        }
        plugin.getServer().getScheduler().runTask(plugin, () -> replaceTemplatePurses(player));
    }

    private void replaceTemplatePurses(Player player) {
        String templateId = PurseRecipe.getTemplatePurseId();
        if (templateId == null) {
            return;
        }
        ItemStack[] contents = player.getInventory().getContents();
        for (int slot = 0; slot < contents.length; slot++) {
            ItemStack item = contents[slot];
            CoinPurseItem.PurseState state = CoinPurseItem.readAuthentic(item);
            if (state != null && templateId.equals(state.id())) {
                player.getInventory().setItem(slot, CoinPurseItem.createEmptyPurse());
            }
        }
        ItemStack cursor = player.getItemOnCursor();
        CoinPurseItem.PurseState cursorState = CoinPurseItem.readAuthentic(cursor);
        if (cursorState != null && templateId.equals(cursorState.id())) {
            player.setItemOnCursor(CoinPurseItem.createEmptyPurse());
        }
        sanitizePlayer(player);
    }

    private void pluginSanitizeLater(Player player) {
        CoinOfTheRealmPlugin plugin = CoinOfTheRealmPlugin.getInstance();
        if (plugin == null) {
            return;
        }
        plugin.getServer().getScheduler().runTask(plugin, () -> sanitizePlayer(player));
    }

    /**
     * Empties forged purses and extra copies that share a purse id.
     *
     * @param player the player
     */
    public static void sanitizePlayer(Player player) {
        java.util.Set<String> seen = new java.util.HashSet<>();
        ItemStack[] contents = player.getInventory().getContents();
        for (int slot = 0; slot < contents.length; slot++) {
            ItemStack item = contents[slot];
            if (!CoinPurseItem.isPurse(item)) {
                continue;
            }
            if (CoinPurseItem.invalidateIfForged(item)) {
                player.getInventory().setItem(slot, item);
                continue;
            }
            CoinPurseItem.PurseState state = CoinPurseItem.readAuthentic(item);
            if (state == null) {
                continue;
            }
            if (!seen.add(state.id())) {
                ItemStack empty = CoinPurseItem.createEmptyPurse();
                player.getInventory().setItem(slot, empty);
            }
        }
    }
}
