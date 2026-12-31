package org.clockworx.cotr.item;

import org.jetbrains.annotations.NotNull;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;

/**
 * PurseSigner - HMAC signatures for purse id, amount, and nonce.
 *
 * Players can edit item NBT in creative or with third-party tools. The plugin
 * only trusts a purse amount when the signature matches HMAC-SHA256 of
 * {@code id|amount|nonce} using a server-side secret. Changing the amount
 * without the secret invalidates the purse.
 */
public final class PurseSigner {

    private static final String HMAC_SHA256 = "HmacSHA256";

    private final byte[] secret;

    /**
     * Creates a signer from a raw secret.
     *
     * @param secret HMAC key bytes
     */
    public PurseSigner(@NotNull byte[] secret) {
        this.secret = secret.clone();
    }

    /**
     * Builds the canonical payload that is signed.
     *
     * @param purseId unique purse id
     * @param amount  stored coins
     * @param nonce   mutation counter
     * @return payload string
     */
    @NotNull
    public static String payload(@NotNull String purseId, int amount, int nonce) {
        return purseId + "|" + amount + "|" + nonce;
    }

    /**
     * Signs a purse payload.
     *
     * @param purseId unique purse id
     * @param amount  stored coins
     * @param nonce   mutation counter
     * @return lowercase hex HMAC
     */
    @NotNull
    public String sign(@NotNull String purseId, int amount, int nonce) {
        try {
            Mac mac = Mac.getInstance(HMAC_SHA256);
            mac.init(new SecretKeySpec(secret, HMAC_SHA256));
            byte[] digest = mac.doFinal(payload(purseId, amount, nonce).getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (Exception e) {
            throw new IllegalStateException("Unable to sign coin purse", e);
        }
    }

    /**
     * Verifies a signature in constant time.
     *
     * @param purseId   unique purse id
     * @param amount    stored coins
     * @param nonce     mutation counter
     * @param signature hex HMAC from the item
     * @return true if the signature matches
     */
    public boolean verify(@NotNull String purseId, int amount, int nonce, String signature) {
        if (signature == null || signature.isEmpty()) {
            return false;
        }
        String expected = sign(purseId, amount, nonce);
        byte[] left = expected.getBytes(StandardCharsets.US_ASCII);
        byte[] right = signature.toLowerCase().getBytes(StandardCharsets.US_ASCII);
        return MessageDigest.isEqual(left, right);
    }
}
