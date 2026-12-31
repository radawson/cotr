package org.clockworx.cotr.item;

/**
 * PurseMath - Deposit and withdraw arithmetic for a fillable coin purse.
 *
 * A purse stores an integer amount in {@code [0, cap]}. Depositing more than
 * the remaining space fills the purse to the cap and returns the unused
 * remainder so the caller can put those coins back in the player's inventory.
 */
public final class PurseMath {

    private PurseMath() {
    }

    /**
     * Result of a purse mutation.
     *
     * @param newAmount amount stored after the operation
     * @param moved     coins actually deposited or withdrawn
     * @param remainder coins that did not fit, or that were not available
     */
    public record Result(int newAmount, int moved, int remainder) {
    }

    /**
     * Clamps a stored amount into the legal purse range.
     *
     * @param amount raw amount
     * @param cap    maximum coins the purse may hold
     * @return amount in {@code [0, cap]}
     */
    public static int clamp(int amount, int cap) {
        int safeCap = Math.max(0, cap);
        if (amount < 0) {
            return 0;
        }
        return Math.min(amount, safeCap);
    }

    /**
     * Deposits coins into a purse.
     *
     * @param current   coins already in the purse
     * @param requested coins the player wants to add
     * @param cap       purse capacity
     * @return the new stored amount, how many coins moved, and the unused remainder
     */
    public static Result deposit(int current, int requested, int cap) {
        int stored = clamp(current, cap);
        int want = Math.max(0, requested);
        int space = Math.max(0, cap) - stored;
        int moved = Math.min(want, space);
        return new Result(stored + moved, moved, want - moved);
    }

    /**
     * Withdraws coins from a purse.
     *
     * @param current   coins already in the purse
     * @param requested coins the player wants to take out
     * @param cap       purse capacity
     * @return the new stored amount, how many coins moved, and the unmet remainder
     */
    public static Result withdraw(int current, int requested, int cap) {
        int stored = clamp(current, cap);
        int want = Math.max(0, requested);
        int moved = Math.min(want, stored);
        return new Result(stored - moved, moved, want - moved);
    }
}
