package org.clockworx.cotr.resourcepack;

import org.jetbrains.annotations.NotNull;

import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

/**
 * PackSendTracker - Generation tokens for delayed COTR pack sends.
 *
 * Join handling waits 20 ticks before sending the pack, and retries wait
 * with exponential backoff. {@code /cotr reload} can refresh the pack while
 * those tasks are still queued. Each player has a generation token:
 * <ul>
 *   <li>A scheduled send captures the token that was current when it was queued.</li>
 *   <li>{@link #invalidate(UUID)} bumps the token and makes older tasks stale.</li>
 *   <li>The task runs only when {@link #isCurrent(UUID, int)} is still true.</li>
 * </ul>
 *
 * This class does not touch Bukkit, so unit tests can check invalidation
 * without starting a Paper server. The listener still cancels the matching
 * {@code BukkitTask} when it can.
 */
public final class PackSendTracker {

    private final Map<UUID, Integer> tokens = new HashMap<>();

    /**
     * Returns the current send token for a player.
     *
     * @param playerId the player's UUID
     * @return the current generation, or 0 if none has been recorded
     */
    public int token(@NotNull UUID playerId) {
        return tokens.getOrDefault(playerId, 0);
    }

    /**
     * Invalidates any send that captured the previous token.
     *
     * Call this on reload refresh, quit, and before replacing a pending send
     * for the same player.
     *
     * @param playerId the player's UUID
     * @return the new current token
     */
    public int invalidate(@NotNull UUID playerId) {
        int next = token(playerId) + 1;
        tokens.put(playerId, next);
        return next;
    }

    /**
     * Returns whether a scheduled send still belongs to the current generation.
     *
     * @param playerId      the player's UUID
     * @param capturedToken the token stored when the task was scheduled
     * @return true if the task should still send the pack
     */
    public boolean isCurrent(@NotNull UUID playerId, int capturedToken) {
        return token(playerId) == capturedToken;
    }

    /**
     * Drops a player who left the server.
     *
     * The token is bumped rather than removed. Removing it would reset the
     * generation to 0, and a stale task that captured 0 could send again.
     *
     * @param playerId the player's UUID
     */
    public void forget(@NotNull UUID playerId) {
        invalidate(playerId);
    }
}
