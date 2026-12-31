package org.clockworx.cotr.item;

/**
 * CurrencyIdentity - Classifies an item from material and PDC flags.
 *
 * Identification never treats a vanilla gold nugget as currency. A coin, bag,
 * or purse must carry the matching PersistentDataContainer key written by this
 * plugin. Unit tests use this class so identification rules stay independent of
 * a running Paper server.
 */
public final class CurrencyIdentity {

    /**
     * Kind of currency item, or {@link #NONE} when the stack is not COTR currency.
     */
    public enum Kind {
        NONE,
        COIN,
        BAG,
        PURSE
    }

    private CurrencyIdentity() {
    }

    /**
     * Classifies an item.
     *
     * Coin identification wins if the coin key is present, matching the original
     * {@link CoinItem#isCoin(org.bukkit.inventory.ItemStack)} contract. Bags and
     * purses are distinct keys and never count as coins.
     *
     * @param hasCoinKey  true if the coin PDC key is present
     * @param hasBagKey   true if the bag PDC key is present and equals 1
     * @param hasPurseKey true if the purse PDC key is present and equals 1
     * @return the currency kind
     */
    public static Kind classify(boolean hasCoinKey, boolean hasBagKey, boolean hasPurseKey) {
        if (hasCoinKey) {
            return Kind.COIN;
        }
        if (hasBagKey) {
            return Kind.BAG;
        }
        if (hasPurseKey) {
            return Kind.PURSE;
        }
        return Kind.NONE;
    }

    /**
     * Returns true when the stack is a plain gold nugget with no COTR keys.
     *
     * @param materialName Bukkit material name, for example {@code GOLD_NUGGET}
     * @param hasCoinKey   coin PDC present
     * @param hasBagKey    bag PDC present
     * @param hasPurseKey  purse PDC present
     * @return true if this is an ordinary gold nugget
     */
    public static boolean isPlainGoldNugget(String materialName, boolean hasCoinKey,
                                            boolean hasBagKey, boolean hasPurseKey) {
        return "GOLD_NUGGET".equals(materialName)
                && classify(hasCoinKey, hasBagKey, hasPurseKey) == Kind.NONE;
    }

    /**
     * Computes the coin value of a classified stack.
     *
     * @param kind         classification result
     * @param stackAmount  ItemStack amount
     * @param bagValue     coins per bag
     * @param purseAmount  amount stored on a purse
     * @param purseTrusted whether the purse amount is plugin-authenticated
     * @param purseCap     purse capacity
     * @return coin value, or 0 for non-currency items
     */
    public static int coinValue(Kind kind, int stackAmount, int bagValue,
                                int purseAmount, boolean purseTrusted, int purseCap) {
        if (kind == null) {
            return 0;
        }
        return switch (kind) {
            case COIN -> CurrencyMath.coinStackValue(stackAmount);
            case BAG -> CurrencyMath.bagStackValue(stackAmount, bagValue);
            case PURSE -> CurrencyMath.purseValue(purseAmount, purseTrusted, purseCap);
            case NONE -> 0;
        };
    }
}
