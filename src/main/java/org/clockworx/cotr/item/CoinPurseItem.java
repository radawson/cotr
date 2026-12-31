package org.clockworx.cotr.item;

import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.ItemMeta;
import org.bukkit.persistence.PersistentDataContainer;
import org.bukkit.persistence.PersistentDataType;
import org.clockworx.cotr.CoinOfTheRealmPlugin;
import org.clockworx.cotr.config.PurseConfig;
import org.jetbrains.annotations.NotNull;
import org.jetbrains.annotations.Nullable;

import java.util.ArrayList;
import java.util.List;

/**
 * CoinPurseItem - Factory, identification, and authenticated amount access
 * for the fillable Coin Purse.
 *
 * A purse is never stackable ({@code max_stack_size} 1) and is not shop
 * currency because its value changes. The stored amount is trusted only when:
 * <ul>
 *   <li>the purse PDC mark is present,</li>
 *   <li>the HMAC signature matches id, amount, and nonce, and</li>
 *   <li>the server ledger agrees with that amount and nonce.</li>
 * </ul>
 */
public final class CoinPurseItem {

    public static final byte PURSE_MARK = 1;

    private CoinPurseItem() {
    }

    /**
     * Creates an empty purse with a fresh ledger id.
     *
     * @return a new Coin Purse containing 0 coins
     */
    @NotNull
    public static ItemStack createEmptyPurse() {
        CoinOfTheRealmPlugin plugin = requirePlugin();
        String id = plugin.getPurseLedger().issueEmptyPurse();
        return createPurse(id, 0, 1);
    }

    /**
     * Rebuilds a purse ItemStack from authenticated fields.
     *
     * @param purseId unique id
     * @param amount  stored coins
     * @param nonce   mutation counter
     * @return the purse item
     */
    @NotNull
    public static ItemStack createPurse(@NotNull String purseId, int amount, int nonce) {
        CoinOfTheRealmPlugin plugin = requirePlugin();
        PurseConfig config = plugin.getConfigManager().getPurseConfig();
        int cap = config.getCap();
        int stored = PurseMath.clamp(amount, cap);

        ItemStack purse = new ItemStack(config.getMaterial(), 1);
        ItemMeta meta = purse.getItemMeta();
        if (meta == null) {
            throw new IllegalStateException("Failed to get ItemMeta for purse material: " + config.getMaterial());
        }

        writeMeta(plugin, meta, purseId, stored, nonce, config);
        purse.setItemMeta(meta);
        purse.setAmount(1);
        return purse;
    }

    /**
     * Checks whether an ItemStack is a Coin Purse.
     *
     * @param item stack to inspect
     * @return true if the purse PDC mark is present
     */
    public static boolean isPurse(@Nullable ItemStack item) {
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
        Byte mark = meta.getPersistentDataContainer().get(purseKey(plugin), PersistentDataType.BYTE);
        return mark != null && mark == PURSE_MARK;
    }

    /**
     * Reads the trusted coin amount from a purse.
     *
     * @param item stack to inspect
     * @return stored coins if authentic, otherwise 0
     */
    public static int getTrustedAmount(@Nullable ItemStack item) {
        PurseState state = readAuthentic(item);
        return state == null ? 0 : state.amount();
    }

    /**
     * Writes a new amount onto an existing purse item, updating lore, nonce,
     * signature, and the ledger.
     *
     * @param item   purse ItemStack (mutated in place)
     * @param amount new stored amount
     * @return true if the item was an authentic purse and was updated
     */
    public static boolean setAmount(@NotNull ItemStack item, int amount) {
        PurseState state = readAuthentic(item);
        if (state == null) {
            return false;
        }
        CoinOfTheRealmPlugin plugin = requirePlugin();
        PurseConfig config = plugin.getConfigManager().getPurseConfig();
        int stored = PurseMath.clamp(amount, config.getCap());
        PurseLedger.Entry entry = plugin.getPurseLedger().update(state.id(), stored);

        ItemMeta meta = item.getItemMeta();
        if (meta == null) {
            return false;
        }
        writeMeta(plugin, meta, state.id(), stored, entry.nonce(), config);
        item.setItemMeta(meta);
        item.setAmount(1);
        return true;
    }

    /**
     * Reads id/amount/nonce if the purse is authentic.
     *
     * @param item stack to inspect
     * @return authentic state, or null
     */
    @Nullable
    public static PurseState readAuthentic(@Nullable ItemStack item) {
        if (!isPurse(item)) {
            return null;
        }
        CoinOfTheRealmPlugin plugin = CoinOfTheRealmPlugin.getInstance();
        if (plugin == null || plugin.getPurseLedger() == null) {
            return null;
        }
        ItemMeta meta = item.getItemMeta();
        if (meta == null) {
            return null;
        }
        PersistentDataContainer pdc = meta.getPersistentDataContainer();
        String id = pdc.get(idKey(plugin), PersistentDataType.STRING);
        Integer amount = pdc.get(amountKey(plugin), PersistentDataType.INTEGER);
        Integer nonce = pdc.get(nonceKey(plugin), PersistentDataType.INTEGER);
        String signature = pdc.get(sigKey(plugin), PersistentDataType.STRING);
        if (id == null || amount == null || nonce == null || signature == null) {
            return null;
        }

        PurseConfig config = plugin.getConfigManager().getPurseConfig();
        if (amount < 0 || amount > config.getCap()) {
            return null;
        }
        if (!plugin.getPurseLedger().getSigner().verify(id, amount, nonce, signature)) {
            return null;
        }

        PurseLedger.Entry ledger = plugin.getPurseLedger().get(id);
        if (ledger == null) {
            plugin.getPurseLedger().registerIfAbsent(id, amount, nonce);
            ledger = plugin.getPurseLedger().get(id);
        }
        if (ledger == null || ledger.amount() != amount || ledger.nonce() != nonce) {
            return null;
        }
        return new PurseState(id, amount, nonce);
    }

    /**
     * If a purse looks like a purse but fails authentication, rewrite it as a
     * newly issued empty purse so cloned or edited items cannot keep value.
     *
     * @param item stack to sanitize
     * @return true if the stack was replaced
     */
    public static boolean invalidateIfForged(@NotNull ItemStack item) {
        if (!isPurse(item)) {
            return false;
        }
        if (readAuthentic(item) != null) {
            return false;
        }
        ItemStack replacement = createEmptyPurse();
        item.setType(replacement.getType());
        item.setAmount(1);
        item.setItemMeta(replacement.getItemMeta());
        return true;
    }

    /**
     * Authenticated purse fields.
     *
     * @param id     unique id
     * @param amount stored coins
     * @param nonce  mutation counter
     */
    public record PurseState(@NotNull String id, int amount, int nonce) {
    }

    private static void writeMeta(@NotNull CoinOfTheRealmPlugin plugin, @NotNull ItemMeta meta,
                                  @NotNull String purseId, int amount, int nonce,
                                  @NotNull PurseConfig config) {
        meta.displayName(Component.text(config.getDisplayName(), NamedTextColor.GOLD)
                .decoration(TextDecoration.ITALIC, false));
        List<Component> lore = new ArrayList<>();
        for (String line : config.getLore()) {
            String rendered = line
                    .replace("{amount}", Integer.toString(amount))
                    .replace("{cap}", Integer.toString(config.getCap()));
            lore.add(Component.text(rendered, NamedTextColor.GRAY).decoration(TextDecoration.ITALIC, false));
        }
        meta.lore(lore);
        NamespacedKey modelKey = config.getItemModelKey();
        if (modelKey != null) {
            meta.setItemModel(modelKey);
        }
        // custom_model_data float 0/1/2 selects empty, partial, or full art
        // through range_dispatch in assets/cotr/items/coin_purse.json.
        int fillState = CurrencyItems.purseFillState(amount, config.getCap());
        var customModelData = meta.getCustomModelDataComponent();
        customModelData.setFloats(java.util.List.of((float) fillState));
        meta.setCustomModelDataComponent(customModelData);
        meta.setMaxStackSize(1);
        meta.setUnbreakable(true);

        PersistentDataContainer pdc = meta.getPersistentDataContainer();
        pdc.set(purseKey(plugin), PersistentDataType.BYTE, PURSE_MARK);
        pdc.set(idKey(plugin), PersistentDataType.STRING, purseId);
        pdc.set(amountKey(plugin), PersistentDataType.INTEGER, amount);
        pdc.set(nonceKey(plugin), PersistentDataType.INTEGER, nonce);
        pdc.set(sigKey(plugin), PersistentDataType.STRING,
                plugin.getPurseLedger().getSigner().sign(purseId, amount, nonce));
    }

    static NamespacedKey purseKey(@NotNull CoinOfTheRealmPlugin plugin) {
        return plugin.getKey(CoinOfTheRealmPlugin.PURSE_NBT_KEY);
    }

    static NamespacedKey amountKey(@NotNull CoinOfTheRealmPlugin plugin) {
        return plugin.getKey(CoinOfTheRealmPlugin.PURSE_AMOUNT_NBT_KEY);
    }

    static NamespacedKey idKey(@NotNull CoinOfTheRealmPlugin plugin) {
        return plugin.getKey(CoinOfTheRealmPlugin.PURSE_ID_NBT_KEY);
    }

    static NamespacedKey nonceKey(@NotNull CoinOfTheRealmPlugin plugin) {
        return plugin.getKey(CoinOfTheRealmPlugin.PURSE_NONCE_NBT_KEY);
    }

    static NamespacedKey sigKey(@NotNull CoinOfTheRealmPlugin plugin) {
        return plugin.getKey(CoinOfTheRealmPlugin.PURSE_SIG_NBT_KEY);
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
