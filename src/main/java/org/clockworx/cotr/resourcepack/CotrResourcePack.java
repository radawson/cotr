package org.clockworx.cotr.resourcepack;

import org.jetbrains.annotations.NotNull;
import org.jetbrains.annotations.Nullable;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

/**
 * CotrResourcePack - Stable identity and status filtering for the COTR pack.
 *
 * Minecraft 1.20.3+ lets a server stack several resource packs on one client.
 * Each pack is identified by a UUID. Coin of the Realm uses one UUID for the
 * life of the plugin so that:
 * <ul>
 *   <li>The pack can sit beside packs from other plugins (for example Werewolf)
 *       instead of replacing them.</li>
 *   <li>A URL or SHA-1 change on {@code /cotr reload} replaces the old COTR
 *       pack by id, rather than inventing a new id from the URL.</li>
 *   <li>{@code PlayerResourcePackStatusEvent} can be ignored unless
 *       {@code event.getID()} is this UUID.</li>
 * </ul>
 *
 * The UUID is {@link UUID#nameUUIDFromBytes(byte[])} of the fixed key
 * {@code coinoftherealm:pack}. It does not depend on the download URL or hash.
 *
 * These helpers do not touch Bukkit, so unit tests can check pack-id stability
 * and the status filter without starting a Paper server.
 */
public final class CotrResourcePack {

    /**
     * Fixed key hashed into {@link #PACK_ID}. Changing this key would look like
     * a different pack to clients that already have the old id loaded.
     */
    public static final String PACK_KEY = "coinoftherealm:pack";

    /**
     * Stable pack UUID sent with every COTR resource-pack request.
     * Derived from {@link #PACK_KEY}, never from the configured URL.
     */
    public static final UUID PACK_ID = UUID.nameUUIDFromBytes(PACK_KEY.getBytes(StandardCharsets.UTF_8));

    private CotrResourcePack() {
    }

    /**
     * Returns the stable COTR pack UUID.
     *
     * @return {@link #PACK_ID}
     */
    @NotNull
    public static UUID packId() {
        return PACK_ID;
    }

    /**
     * Returns whether a resource-pack status event belongs to Coin of the Realm.
     *
     * Paper fires {@code PlayerResourcePackStatusEvent} for every server pack
     * the client reports on. Status from another plugin's pack must not trigger
     * COTR retries, kicks, or "loaded" logs.
     *
     * @param eventPackId the UUID from {@code PlayerResourcePackStatusEvent.getID()}
     * @return true only when {@code eventPackId} equals {@link #PACK_ID}
     */
    public static boolean isCotrPack(@Nullable UUID eventPackId) {
        return PACK_ID.equals(eventPackId);
    }

    /**
     * Normalizes a configured SHA-1 hash for Adventure's {@code ResourcePackInfo}.
     *
     * Adventure requires a non-null hash string. An empty string means the
     * client should skip hash verification. Null, blank, or whitespace-only
     * config values become {@code ""}.
     *
     * @param configuredHash the hash from config.yml, or null
     * @return a trimmed hash, or {@code ""} when verification is disabled
     */
    @NotNull
    public static String adventureHash(@Nullable String configuredHash) {
        if (configuredHash == null) {
            return "";
        }
        String trimmed = configuredHash.trim();
        return trimmed.isEmpty() ? "" : trimmed;
    }

    /**
     * Returns whether {@code hash} is a 40-character SHA-1 hex string.
     *
     * @param hash the candidate hash; empty is not valid (callers treat empty
     *             as "no verification" before calling this)
     * @return true if the hash can be sent as SHA-1 verification
     */
    public static boolean isValidSha1Hex(@Nullable String hash) {
        if (hash == null || hash.length() != 40) {
            return false;
        }
        for (int i = 0; i < hash.length(); i++) {
            if (Character.digit(hash.charAt(i), 16) < 0) {
                return false;
            }
        }
        return true;
    }

    /**
     * Whether the Adventure request should mark the COTR pack as required.
     *
     * Always {@code false}. The previous {@code setResourcePack} path sent an
     * optional pack. Decline handling stayed on the server: retries, and
     * {@code kick-on-decline} when {@code prompt} is false. A required pack
     * makes vanilla clients disconnect on decline, which skips those retries
     * and the optional kick.
     *
     * {@code prompt} still controls whether a prompt component is shown.
     * {@code kickOnDecline} still controls the server-side kick after a decline.
     *
     * @param prompt         {@code resource-pack.prompt}
     * @param kickOnDecline  {@code resource-pack.kick-on-decline}
     * @return false so the client stays connected after a decline
     */
    public static boolean sendAsRequired(boolean prompt, boolean kickOnDecline) {
        return false;
    }
}
