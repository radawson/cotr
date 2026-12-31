package org.clockworx.cotr.item;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Unit tests for bag/coin value math, purse caps, and identification.
 * These tests do not start a Paper server.
 */
class CurrencyMathTest {

    @Test
    void coinStackIsWorthItsSize() {
        assertEquals(1, CurrencyMath.coinStackValue(1));
        assertEquals(64, CurrencyMath.coinStackValue(64));
        assertEquals(0, CurrencyMath.coinStackValue(0));
    }

    @Test
    void bagStackIsWorthSixtyFourEach() {
        assertEquals(64, CurrencyMath.bagStackValue(1, 64));
        assertEquals(4096, CurrencyMath.bagStackValue(64, 64));
        assertEquals(0, CurrencyMath.bagStackValue(0, 64));
    }

    @Test
    void walletTotalAddsCoinsBagsAndPurses() {
        int coins = CurrencyMath.coinStackValue(10);
        int bags = CurrencyMath.bagStackValue(2, 64);
        int purse = CurrencyMath.purseValue(100, true, 4096);
        assertEquals(10 + 128 + 100, CurrencyMath.totalPhysicalCoins(coins, bags, purse));
    }

    @Test
    void bagsFromCoinsSplitsRemainder() {
        assertArrayEquals(new int[] {2, 10}, CurrencyMath.bagsFromCoins(138, 64));
        assertArrayEquals(new int[] {0, 0}, CurrencyMath.bagsFromCoins(0, 64));
    }

    @Test
    void purseDepositFillsToCapAndReturnsRemainder() {
        PurseMath.Result empty = PurseMath.deposit(0, 0, 4096);
        assertEquals(0, empty.newAmount());
        assertEquals(0, empty.moved());

        PurseMath.Result partial = PurseMath.deposit(100, 50, 4096);
        assertEquals(150, partial.newAmount());
        assertEquals(50, partial.moved());
        assertEquals(0, partial.remainder());

        PurseMath.Result overflow = PurseMath.deposit(4000, 200, 4096);
        assertEquals(4096, overflow.newAmount());
        assertEquals(96, overflow.moved());
        assertEquals(104, overflow.remainder());

        PurseMath.Result full = PurseMath.deposit(4096, 10, 4096);
        assertEquals(4096, full.newAmount());
        assertEquals(0, full.moved());
        assertEquals(10, full.remainder());
    }

    @Test
    void purseWithdrawStopsAtZero() {
        PurseMath.Result some = PurseMath.withdraw(80, 30, 4096);
        assertEquals(50, some.newAmount());
        assertEquals(30, some.moved());

        PurseMath.Result all = PurseMath.withdraw(80, 80, 4096);
        assertEquals(0, all.newAmount());
        assertEquals(80, all.moved());

        PurseMath.Result tooMuch = PurseMath.withdraw(20, 50, 4096);
        assertEquals(0, tooMuch.newAmount());
        assertEquals(20, tooMuch.moved());
        assertEquals(30, tooMuch.remainder());
    }

    @Test
    void purseClampKeepsAmountInRange() {
        assertEquals(0, PurseMath.clamp(-5, 4096));
        assertEquals(4096, PurseMath.clamp(5000, 4096));
        assertEquals(12, PurseMath.clamp(12, 4096));
    }

    @Test
    void plainGoldNuggetNeverCounts() {
        assertTrue(CurrencyIdentity.isPlainGoldNugget("GOLD_NUGGET", false, false, false));
        assertEquals(CurrencyIdentity.Kind.NONE, CurrencyIdentity.classify(false, false, false));
        assertEquals(0, CurrencyIdentity.coinValue(
                CurrencyIdentity.Kind.NONE, 64, 64, 100, true, 4096));
    }

    @Test
    void identificationPrefersCoinThenBagThenPurse() {
        assertEquals(CurrencyIdentity.Kind.COIN, CurrencyIdentity.classify(true, false, false));
        assertEquals(CurrencyIdentity.Kind.BAG, CurrencyIdentity.classify(false, true, false));
        assertEquals(CurrencyIdentity.Kind.PURSE, CurrencyIdentity.classify(false, false, true));
        assertFalse(CurrencyIdentity.isPlainGoldNugget("GOLD_NUGGET", true, false, false));
    }

    @Test
    void bagAndPurseValuesUseSharedMath() {
        assertEquals(64, CurrencyIdentity.coinValue(
                CurrencyIdentity.Kind.COIN, 64, 64, 0, false, 4096));
        assertEquals(128, CurrencyIdentity.coinValue(
                CurrencyIdentity.Kind.BAG, 2, 64, 0, false, 4096));
        assertEquals(250, CurrencyIdentity.coinValue(
                CurrencyIdentity.Kind.PURSE, 1, 64, 250, true, 4096));
        assertEquals(0, CurrencyIdentity.coinValue(
                CurrencyIdentity.Kind.PURSE, 1, 64, 250, false, 4096));
    }

    @Test
    void purseFillStateSelectsEmptyPartialAndFull() {
        assertEquals(0, fillState(0, 4096));
        assertEquals(1, fillState(1, 4096));
        assertEquals(1, fillState(4095, 4096));
        assertEquals(2, fillState(4096, 4096));
    }

    @Test
    void purseSignatureRejectsTamperedAmount() {
        PurseSigner signer = new PurseSigner("test-secret-key-32-bytes-long!!".getBytes());
        String id = "purse-1";
        String signature = signer.sign(id, 10, 1);
        assertTrue(signer.verify(id, 10, 1, signature));
        assertFalse(signer.verify(id, 11, 1, signature));
        assertFalse(signer.verify(id, 10, 2, signature));
    }

    private static int fillState(int amount, int cap) {
        if (amount <= 0) {
            return 0;
        }
        if (cap > 0 && amount >= cap) {
            return 2;
        }
        return 1;
    }
}
