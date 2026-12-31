package org.clockworx.cotr.item;

import org.bukkit.Bukkit;
import org.bukkit.NamespacedKey;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.ShapelessRecipe;
import org.clockworx.cotr.CoinOfTheRealmPlugin;
import org.clockworx.cotr.config.PurseConfig;
import org.jetbrains.annotations.NotNull;

/**
 * PurseRecipe - Registers or removes the shapeless Coin Purse recipe.
 *
 * Default ingredients are one leather and one gold nugget. The recipe result
 * is a freshly issued empty purse. Coins, bags, and purses are rejected as
 * ingredients by {@link org.clockworx.cotr.listener.CurrencyListener}.
 */
public final class PurseRecipe {

    private static String templatePurseId;

    private PurseRecipe() {
    }

    /**
     * Id of the preview purse used as the recipe result. Crafted copies that
     * still carry this id are replaced with freshly issued purses.
     *
     * @return template id, or null if the recipe is not registered
     */
    public static String getTemplatePurseId() {
        return templatePurseId;
    }

    /**
     * Recipe key used for registration and removal.
     *
     * @param plugin plugin instance
     * @return namespaced recipe key
     */
    @NotNull
    public static NamespacedKey key(@NotNull CoinOfTheRealmPlugin plugin) {
        return plugin.getKey("coin_purse");
    }

    /**
     * Registers the recipe when purses and the recipe flag are enabled.
     *
     * @param plugin plugin instance
     */
    public static void register(@NotNull CoinOfTheRealmPlugin plugin) {
        unregister(plugin);
        PurseConfig config = plugin.getConfigManager().getPurseConfig();
        if (!config.isEnabled() || !config.isRecipeEnabled()) {
            plugin.getLogger().info("Coin Purse recipe is disabled");
            return;
        }
        ItemStack template = CoinPurseItem.createEmptyPurse();
        CoinPurseItem.PurseState state = CoinPurseItem.readAuthentic(template);
        templatePurseId = state == null ? null : state.id();
        ShapelessRecipe recipe = new ShapelessRecipe(key(plugin), template);
        recipe.addIngredient(config.getRecipeBase());
        recipe.addIngredient(config.getRecipeToken());
        Bukkit.addRecipe(recipe);
        plugin.getLogger().info("Registered Coin Purse recipe: "
                + config.getRecipeBase() + " + " + config.getRecipeToken());
    }

    /**
     * Removes the recipe if it is currently registered.
     *
     * @param plugin plugin instance
     */
    public static void unregister(@NotNull CoinOfTheRealmPlugin plugin) {
        Bukkit.removeRecipe(key(plugin));
        templatePurseId = null;
    }
}
