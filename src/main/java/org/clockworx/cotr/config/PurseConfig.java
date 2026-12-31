package org.clockworx.cotr.config;

import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.jetbrains.annotations.NotNull;
import org.jetbrains.annotations.Nullable;

import java.util.List;

/**
 * PurseConfig - Appearance, capacity, and recipe settings for the Coin Purse.
 *
 * A purse stores a variable number of coins up to {@link #getCap()} (default
 * 4,096). Lore lines may include {@code {amount}} and {@code {cap}}
 * placeholders that are filled in whenever the stored amount changes.
 */
public class PurseConfig {

    private final boolean enabled;
    private final Material material;
    private final String displayName;
    private final List<String> lore;
    private final String modelNamespace;
    private final String modelKey;
    private final int cap;
    private final boolean recipeEnabled;
    private final Material recipeBase;
    private final Material recipeToken;

    /**
     * Creates a purse configuration snapshot.
     *
     * @param enabled        whether purses are enabled
     * @param material       base material
     * @param displayName    custom name
     * @param lore           lore template lines
     * @param modelNamespace item_model namespace
     * @param modelKey       item_model key
     * @param cap            maximum stored coins
     * @param recipeEnabled  whether the crafting recipe is registered
     * @param recipeBase     first shapeless ingredient (default leather)
     * @param recipeToken    second shapeless ingredient (default gold nugget)
     */
    public PurseConfig(boolean enabled, @NotNull Material material, @NotNull String displayName,
                       @NotNull List<String> lore, @Nullable String modelNamespace,
                       @Nullable String modelKey, int cap, boolean recipeEnabled,
                       @NotNull Material recipeBase, @NotNull Material recipeToken) {
        this.enabled = enabled;
        this.material = material;
        this.displayName = displayName;
        this.lore = List.copyOf(lore);
        this.modelNamespace = modelNamespace;
        this.modelKey = modelKey;
        this.cap = cap;
        this.recipeEnabled = recipeEnabled;
        this.recipeBase = recipeBase;
        this.recipeToken = recipeToken;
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

    @Nullable
    public NamespacedKey getItemModelKey() {
        if (modelNamespace != null && modelKey != null) {
            return new NamespacedKey(modelNamespace, modelKey);
        }
        return null;
    }

    /**
     * Maximum coins a purse may hold.
     *
     * @return capacity, default 4096
     */
    public int getCap() {
        return cap;
    }

    public boolean isRecipeEnabled() {
        return recipeEnabled;
    }

    @NotNull
    public Material getRecipeBase() {
        return recipeBase;
    }

    @NotNull
    public Material getRecipeToken() {
        return recipeToken;
    }
}
