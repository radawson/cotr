package org.clockworx.cotr.config;

import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.jetbrains.annotations.NotNull;
import org.jetbrains.annotations.Nullable;

import java.util.List;

/**
 * BagConfig - Appearance and value of the Bag of Coins denomination.
 *
 * A bag is a fixed-value item: one bag is always worth {@link #getValue()}
 * coins (default 64). Bags stack, so a full stack of 64 bags is 4,096 coins.
 * The item is created with the same components every time so Shopkeepers can
 * match it as {@code high-currency-item}.
 */
public class BagConfig {

    private final boolean enabled;
    private final Material material;
    private final String displayName;
    private final List<String> lore;
    private final String modelNamespace;
    private final String modelKey;
    private final int value;
    private final int maxStackSize;

    /**
     * Creates a bag configuration snapshot.
     *
     * @param enabled        whether bags are enabled
     * @param material       base material
     * @param displayName    custom name
     * @param lore           lore lines
     * @param modelNamespace item_model namespace
     * @param modelKey       item_model key
     * @param value          coins per bag
     * @param maxStackSize   stack size (1-64)
     */
    public BagConfig(boolean enabled, @NotNull Material material, @NotNull String displayName,
                     @NotNull List<String> lore, @Nullable String modelNamespace,
                     @Nullable String modelKey, int value, int maxStackSize) {
        this.enabled = enabled;
        this.material = material;
        this.displayName = displayName;
        this.lore = List.copyOf(lore);
        this.modelNamespace = modelNamespace;
        this.modelKey = modelKey;
        this.value = value;
        this.maxStackSize = maxStackSize;
    }

    public boolean isEnabled() {
        return enabled;
    }

    @NotNull
    public Material getMaterial() {
        return material;
    }

    @NotNull
    public String getDisplayName() {
        return displayName;
    }

    @NotNull
    public List<String> getLore() {
        return lore;
    }

    /**
     * Item model key used with {@code ItemMeta.setItemModel()}.
     *
     * @return namespaced model key, or null if unset
     */
    @Nullable
    public NamespacedKey getItemModelKey() {
        if (modelNamespace != null && modelKey != null) {
            return new NamespacedKey(modelNamespace, modelKey);
        }
        return null;
    }

    /**
     * Coins represented by a single bag.
     *
     * @return bag value, default 64
     */
    public int getValue() {
        return value;
    }

    public int getMaxStackSize() {
        return maxStackSize;
    }
}
