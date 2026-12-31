package org.clockworx.cotr.item;

import org.bukkit.entity.Player;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.PlayerInventory;
import org.clockworx.cotr.CoinOfTheRealmPlugin;
import org.jetbrains.annotations.NotNull;
import org.jetbrains.annotations.Nullable;

import java.util.HashMap;
import java.util.HashSet;
import java.util.Set;

/**
 * CurrencyItems - Wallet counting and inventory movement for coins, bags, and purses.
 *
 * Bank deposits, bag conversion, and purse fill/empty all go through this class
 * so a bag always counts as {@code bag.value} coins and a trusted purse counts
 * as its stored amount. Plain gold nuggets never contribute.
 */
public final class CurrencyItems {

    private CurrencyItems() {
    }

    /**
     * Coin value of a single ItemStack.
     *
     * @param item stack to inspect
     * @return coins represented by the stack, or 0 if it is not COTR currency
     */
    public static int getCoinValue(@Nullable ItemStack item) {
        if (item == null) {
            return 0;
        }
        CoinOfTheRealmPlugin plugin = CoinOfTheRealmPlugin.getInstance();
        if (plugin == null) {
            return 0;
        }

        boolean coin = CoinItem.isCoin(item);
        boolean bag = !coin && CoinBagItem.isBag(item);
        boolean purse = !coin && !bag && CoinPurseItem.isPurse(item);
        CurrencyIdentity.Kind kind = CurrencyIdentity.classify(coin, bag, purse);
        int bagValue = plugin.getConfigManager().getBagConfig().getValue();
        int purseCap = plugin.getConfigManager().getPurseConfig().getCap();
        int purseAmount = 0;
        boolean trusted = false;
        if (kind == CurrencyIdentity.Kind.PURSE) {
            CoinPurseItem.PurseState state = CoinPurseItem.readAuthentic(item);
            trusted = state != null;
            purseAmount = trusted ? state.amount() : 0;
        }
        return CurrencyIdentity.coinValue(kind, item.getAmount(), bagValue, purseAmount, trusted, purseCap);
    }

    /**
     * Counts every physical coin a player is carrying: loose coins, bags, and
     * trusted purse contents. Duplicate purse ids in the same inventory only
     * count once.
     *
     * @param player the player
     * @return total coins
     */
    public static int countPhysicalCoins(@NotNull Player player) {
        int total = 0;
        Set<String> seenPurses = new HashSet<>();
        for (ItemStack item : player.getInventory().getContents()) {
            if (item == null) {
                continue;
            }
            if (CoinPurseItem.isPurse(item)) {
                CoinPurseItem.PurseState state = CoinPurseItem.readAuthentic(item);
                if (state == null || !seenPurses.add(state.id())) {
                    continue;
                }
                total += state.amount();
                continue;
            }
            total += getCoinValue(item);
        }
        return total;
    }

    /**
     * Counts only loose coins (not bags or purses).
     *
     * @param player the player
     * @return loose coin count
     */
    public static int countLooseCoins(@NotNull Player player) {
        int total = 0;
        for (ItemStack item : player.getInventory().getContents()) {
            if (item != null && CoinItem.isCoin(item)) {
                total += item.getAmount();
            }
        }
        return total;
    }

    /**
     * Counts bags in the player's inventory.
     *
     * @param player the player
     * @return bag count
     */
    public static int countBags(@NotNull Player player) {
        int total = 0;
        for (ItemStack item : player.getInventory().getContents()) {
            if (item != null && CoinBagItem.isBag(item)) {
                total += item.getAmount();
            }
        }
        return total;
    }

    /**
     * Removes a coin value from the player's inventory.
     *
     * Order: loose coins, then bags (breaking a bag and returning leftover
     * coins when needed), then trusted purse contents.
     *
     * @param player the player
     * @param amount coins to remove
     * @return true if the full amount was removed
     */
    public static boolean removeCoinValue(@NotNull Player player, int amount) {
        if (amount <= 0) {
            return true;
        }
        if (countPhysicalCoins(player) < amount) {
            return false;
        }

        amount = removeLooseCoins(player, amount);
        if (amount <= 0) {
            return true;
        }

        amount = removeBags(player, amount);
        if (amount <= 0) {
            return true;
        }

        amount = removeFromPurses(player, amount);
        return amount <= 0;
    }

    /**
     * Removes coin value from bags only, breaking a bag and returning leftover
     * coins when the remaining amount is smaller than one bag.
     *
     * @param player the player
     * @param amount coins to take from bags
     * @return remaining coins that bags could not cover
     */
    public static int removeBagValue(@NotNull Player player, int amount) {
        return removeBags(player, amount);
    }

    /**
     * Removes loose coins only.
     *
     * @param player the player
     * @param amount coins to remove
     * @return remaining coins that could not be taken from loose stacks
     */
    public static int removeLooseCoins(@NotNull Player player, int amount) {
        PlayerInventory inventory = player.getInventory();
        ItemStack[] contents = inventory.getContents();
        for (int slot = 0; slot < contents.length && amount > 0; slot++) {
            ItemStack item = contents[slot];
            if (item == null || !CoinItem.isCoin(item)) {
                continue;
            }
            int take = Math.min(item.getAmount(), amount);
            int left = item.getAmount() - take;
            if (left <= 0) {
                inventory.setItem(slot, null);
            } else {
                item.setAmount(left);
            }
            amount -= take;
        }
        return amount;
    }

    /**
     * Gives loose coins to a player, dropping overflow.
     *
     * @param player the player
     * @param amount coins to give
     */
    public static void giveCoins(@NotNull Player player, int amount) {
        while (amount > 0) {
            int stackSize = Math.min(amount, 64);
            giveOrDrop(player, CoinItem.createCoin(stackSize));
            amount -= stackSize;
        }
    }

    /**
     * Gives bags to a player, dropping overflow.
     *
     * @param player the player
     * @param amount bags to give
     */
    public static void giveBags(@NotNull Player player, int amount) {
        int max = CoinOfTheRealmPlugin.getInstance().getConfigManager().getBagConfig().getMaxStackSize();
        while (amount > 0) {
            int stackSize = Math.min(amount, max);
            giveOrDrop(player, CoinBagItem.createBag(stackSize));
            amount -= stackSize;
        }
    }

    /**
     * Gives one item, dropping overflow at the player's feet.
     *
     * @param player the player
     * @param item   stack to give
     */
    public static void giveOrDrop(@NotNull Player player, @NotNull ItemStack item) {
        HashMap<Integer, ItemStack> overflow = player.getInventory().addItem(item);
        for (ItemStack leftover : overflow.values()) {
            player.getWorld().dropItemNaturally(player.getLocation(), leftover);
        }
    }

    /**
     * Finds the purse the player is holding, preferring the main hand, then
     * the off hand, then the first authentic purse in the inventory.
     *
     * @param player the player
     * @return slot index, or -1 if none
     */
    public static int findPurseSlot(@NotNull Player player) {
        PlayerInventory inventory = player.getInventory();
        ItemStack main = inventory.getItemInMainHand();
        if (CoinPurseItem.readAuthentic(main) != null) {
            return inventory.getHeldItemSlot();
        }
        ItemStack off = inventory.getItemInOffHand();
        if (CoinPurseItem.readAuthentic(off) != null) {
            return 40;
        }
        ItemStack[] contents = inventory.getContents();
        for (int slot = 0; slot < contents.length; slot++) {
            if (CoinPurseItem.readAuthentic(contents[slot]) != null) {
                return slot;
            }
        }
        return -1;
    }

    /**
     * Maps a purse amount onto the resource-pack fill state stored in
     * custom_model_data: 0 empty, 1 partly full, 2 full.
     *
     * @param amount stored coins
     * @param cap    purse capacity
     * @return fill state 0, 1, or 2
     */
    public static int purseFillState(int amount, int cap) {
        if (amount <= 0) {
            return 0;
        }
        if (cap > 0 && amount >= cap) {
            return 2;
        }
        return 1;
    }

    private static int removeBags(@NotNull Player player, int amount) {
        int bagValue = CoinOfTheRealmPlugin.getInstance().getConfigManager().getBagConfig().getValue();
        if (bagValue <= 0) {
            return amount;
        }
        PlayerInventory inventory = player.getInventory();
        ItemStack[] contents = inventory.getContents();
        for (int slot = 0; slot < contents.length && amount > 0; slot++) {
            ItemStack item = contents[slot];
            if (item == null || !CoinBagItem.isBag(item)) {
                continue;
            }
            while (item.getAmount() > 0 && amount > 0) {
                item.setAmount(item.getAmount() - 1);
                if (item.getAmount() <= 0) {
                    inventory.setItem(slot, null);
                }
                if (amount >= bagValue) {
                    amount -= bagValue;
                } else {
                    int leftover = bagValue - amount;
                    amount = 0;
                    giveCoins(player, leftover);
                }
            }
        }
        return amount;
    }

    private static int removeFromPurses(@NotNull Player player, int amount) {
        PlayerInventory inventory = player.getInventory();
        ItemStack[] contents = inventory.getContents();
        Set<String> seen = new HashSet<>();
        for (int slot = 0; slot < contents.length && amount > 0; slot++) {
            ItemStack item = contents[slot];
            CoinPurseItem.PurseState state = CoinPurseItem.readAuthentic(item);
            if (state == null || !seen.add(state.id())) {
                continue;
            }
            int take = Math.min(state.amount(), amount);
            if (take > 0) {
                CoinPurseItem.setAmount(item, state.amount() - take);
                inventory.setItem(slot, item);
                amount -= take;
            }
        }
        return amount;
    }
}
