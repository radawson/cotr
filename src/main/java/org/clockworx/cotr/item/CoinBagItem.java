package org.clockworx.cotr.item;

import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.ItemMeta;
import org.bukkit.persistence.PersistentDataType;
import org.clockworx.cotr.CoinOfTheRealmPlugin;
import org.clockworx.cotr.config.BagConfig;
import org.jetbrains.annotations.NotNull;
import org.jetbrains.annotations.Nullable;

import java.util.ArrayList;
import java.util.List;

/**
 * CoinBagItem - Factory and identification for the Bag of Coins.
 *
 * A bag is a fixed denomination worth {@code bag.value} coins (default 64).
 * Every bag is created with the same name, lore, model, and PDC so the item
 * can be pasted into Shopkeepers {@code high-currency-item}. Identification
 * requires the {@code coinoftherealm:coin_bag} byte key; a plain gold nugget
 * never matches.
 */
public final class CoinBagItem {

    /** PDC value written on every authentic bag. */
    public static final byte BAG_MARK = 1;

    private CoinBagItem() {
    }

    /**
     * Creates a stack of bags.
     *
     * @param amount stack size (1-64)
     * @return a new bag ItemStack
     */
    @NotNull
    public static ItemStack createBag(int amount) {
        CoinOfTheRealmPlugin plugin = requirePlugin();
        BagConfig config = plugin.getConfigManager().getBagConfig();
        int max = Math.max(1, config.getMaxStackSize());
        if (amount < 1 || amount > max) {
            throw new IllegalArgumentException("Bag amount must be between 1 and " + max);
        }

        ItemStack bag = new ItemStack(config.getMaterial(), amount);
        ItemMeta meta = bag.getItemMeta();
        if (meta == null) {
            throw new IllegalStateException("Failed to get ItemMeta for bag material: " + config.getMaterial());
        }

        applyAppearance(meta, config);
        meta.setMaxStackSize(config.getMaxStackSize());
        meta.setUnbreakable(true);
        meta.getPersistentDataContainer().set(bagKey(plugin), PersistentDataType.BYTE, BAG_MARK);
        bag.setItemMeta(meta);
        return bag;
    }

    /**
     * Creates a single bag.
     *
     * @return one Bag of Coins
     */
    @NotNull
    public static ItemStack createBag() {
        return createBag(1);
    }

    /**
     * Checks whether an ItemStack is a Bag of Coins.
     *
     * @param item stack to inspect
     * @return true if the bag PDC mark is present
     */
    public static boolean isBag(@Nullable ItemStack item) {
        if (item == null || item.getType() == Material.AIR) {
            return false;
        }
        CoinOfTheRealmPlugin plugin = CoinOfTheRealmPlugin.getInstance();
        if (plugin == null) {
            return false;
        }
        ItemMeta meta = item.getItemMeta();
        if (meta == null) {
            return false;
        }
        Byte mark = meta.getPersistentDataContainer().get(bagKey(plugin), PersistentDataType.BYTE);
        return mark != null && mark == BAG_MARK && !CoinItem.isCoin(item);
    }

    /**
     * Coin value of a bag stack.
     *
     * @param item stack to inspect
     * @return {@code stackSize * bagValue}, or 0 if not a bag
     */
    public static int getCoinValue(@Nullable ItemStack item) {
        if (!isBag(item)) {
            return 0;
        }
        int bagValue = CoinOfTheRealmPlugin.getInstance().getConfigManager().getBagConfig().getValue();
        return CurrencyMath.bagStackValue(item.getAmount(), bagValue);
    }

    private static void applyAppearance(@NotNull ItemMeta meta, @NotNull BagConfig config) {
        meta.displayName(Component.text(config.getDisplayName(), NamedTextColor.GOLD)
                .decoration(TextDecoration.ITALIC, false));
        List<Component> lore = new ArrayList<>();
        for (String line : config.getLore()) {
            lore.add(Component.text(line, NamedTextColor.GRAY).decoration(TextDecoration.ITALIC, false));
        }
        meta.lore(lore);
        NamespacedKey modelKey = config.getItemModelKey();
        if (modelKey != null) {
            meta.setItemModel(modelKey);
        }
    }

    @NotNull
    static NamespacedKey bagKey(@NotNull CoinOfTheRealmPlugin plugin) {
        return plugin.getKey(CoinOfTheRealmPlugin.COIN_BAG_NBT_KEY);
    }

    @NotNull
    private static CoinOfTheRealmPlugin requirePlugin() {
        CoinOfTheRealmPlugin plugin = CoinOfTheRealmPlugin.getInstance();
        if (plugin == null) {
            throw new IllegalStateException("Plugin instance not available");
        }
        return plugin;
    }
}
