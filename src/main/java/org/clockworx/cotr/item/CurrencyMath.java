package org.clockworx.cotr.item;

/**
 * CurrencyMath - Pure coin-value arithmetic for coins, bags, and purses.
 *
 * These helpers do not touch Bukkit. Bank deposits, wallet totals, and unit
 * tests all share the same rules:
 * <ul>
 *   <li>A coin stack is worth its stack size (1 coin per item).</li>
 *   <li>A bag stack is worth {@code stackSize * bagValue} coins.</li>
 *   <li>A trusted purse is worth the amount stored in its PDC.</li>
 *   <li>Anything else, including a plain gold nugget, is worth 0.</li>
 * </ul>
 */
public final class CurrencyMath {

    private CurrencyMath() {
    }

    /**
     * Returns the coin value of a loose coin stack.
     *
     * @param stackAmount the ItemStack amount
     * @return {@code stackAmount} when positive, otherwise 0
     */
    public static int coinStackValue(int stackAmount) {
        return Math.max(0, stackAmount);
    }

    /**
     * Returns the coin value of a bag stack.
     *
     * @param stackAmount number of bags in the stack
     * @param bagValue    coins represented by one bag
     * @return total coins, or 0 if either input is not positive
     */
    public static int bagStackValue(int stackAmount, int bagValue) {
        if (stackAmount <= 0 || bagValue <= 0) {
            return 0;
        }
        return stackAmount * bagValue;
    }

    /**
     * Returns the coin value of a purse.
     *
     * Untrusted purses (bad signature, unknown id, duplicate clone) contribute
     * nothing so a forged amount cannot inflate a wallet total.
     *
     * @param storedAmount amount written on the item
     * @param trusted      whether the plugin accepts that amount
     * @param cap          configured purse capacity
     * @return stored amount clamped to {@code [0, cap]}, or 0 if untrusted
     */
    public static int purseValue(int storedAmount, boolean trusted, int cap) {
        if (!trusted) {
            return 0;
        }
        if (cap < 0) {
            cap = 0;
        }
        if (storedAmount < 0) {
            return 0;
        }
        return Math.min(storedAmount, cap);
    }

    /**
     * Combines coin, bag, and purse values into one wallet total.
     *
     * @param coinValue  coins from loose coin stacks
     * @param bagValue   coins from bag stacks
     * @param purseValue coins from trusted purses
     * @return the sum of the three sources
     */
    public static int totalPhysicalCoins(int coinValue, int bagValue, int purseValue) {
        return Math.max(0, coinValue) + Math.max(0, bagValue) + Math.max(0, purseValue);
    }

    /**
     * Converts a coin amount into whole bags and leftover coins.
     *
     * @param coins    coins available
     * @param bagValue coins per bag
     * @return {@code [bags, remainder]}
     */
    public static int[] bagsFromCoins(int coins, int bagValue) {
        if (coins <= 0 || bagValue <= 0) {
            return new int[] {0, Math.max(0, coins)};
        }
        return new int[] {coins / bagValue, coins % bagValue};
    }
}
