package org.clockworx.cotr.listener;

import net.kyori.adventure.resource.ResourcePackInfo;
import net.kyori.adventure.resource.ResourcePackRequest;
import net.kyori.adventure.text.Component;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.player.PlayerJoinEvent;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.event.player.PlayerResourcePackStatusEvent;
import org.bukkit.scheduler.BukkitTask;
import org.clockworx.cotr.CoinOfTheRealmPlugin;
import org.clockworx.cotr.resourcepack.CotrResourcePack;
import org.clockworx.cotr.resourcepack.PackSendTracker;
import org.jetbrains.annotations.Nullable;

import java.net.URI;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;

/**
 * CoinListener - Handles events related to coin items
 *
 * This listener manages:
 * - Resource pack application on player join
 * - Resource pack status tracking and retries
 * - Re-sending the COTR pack after {@code /cotr reload} when the URL or hash changes
 *
 * Coins behave like vanilla items - they drop and pick up normally.
 * The custom model is applied via the item_model component and rendered
 * by the resource pack automatically.
 *
 * The pack is sent with Adventure's multi-pack API and {@code replace(false)}
 * so it stacks with packs from other plugins instead of replacing them.
 * Status events are handled only when {@code event.getID()} is the stable
 * COTR pack UUID.
 */
public class CoinListener implements Listener {

    // Track retry attempts per player
    private final Map<UUID, Integer> retryCounts = new HashMap<>();
    private final Map<UUID, Long> lastRetryTimes = new HashMap<>();
    // Track players who have successfully loaded the resource pack
    private final Map<UUID, Boolean> packLoaded = new HashMap<>();
    // Delayed join/retry sends, cancelled or invalidated on reload
    private final Map<UUID, BukkitTask> pendingPackTasks = new HashMap<>();
    private final PackSendTracker packSendTracker = new PackSendTracker();

    /**
     * Handles when a player joins the server.
     * Automatically applies the resource pack if configured.
     *
     * @param event The PlayerJoinEvent
     */
    @EventHandler(priority = EventPriority.NORMAL)
    public void onPlayerJoin(PlayerJoinEvent event) {
        Player player = event.getPlayer();
        CoinOfTheRealmPlugin plugin = CoinOfTheRealmPlugin.getInstance();
        if (plugin == null) {
            return;
        }

        plugin.debug("CoinListener.onPlayerJoin() - player={}", player.getName());

        // Reset retry tracking and cancel any leftover send from a previous session
        UUID joinId = player.getUniqueId();
        invalidatePendingSend(joinId);
        clearPlayerTracking(joinId);

        String resourcePackUrl = plugin.getConfigManager().getResourcePackUrl();
        plugin.debug("CoinListener.onPlayerJoin() - Resource pack URL: {}",
                resourcePackUrl != null && !resourcePackUrl.isEmpty() ? "configured" : "not configured");

        // Only apply resource pack if URL is configured
        if (resourcePackUrl == null || resourcePackUrl.isEmpty()) {
            plugin.debug("CoinListener.onPlayerJoin() - Resource pack URL not configured, skipping");
            return;
        }

        // Log resource pack URL (truncated if very long)
        String urlDisplay = resourcePackUrl.length() > 80 ? resourcePackUrl.substring(0, 77) + "..." : resourcePackUrl;
        plugin.getLogger().info("Applying resource pack to " + player.getName() + ": " + urlDisplay);
        plugin.debug("CoinListener.onPlayerJoin() - Full resource pack URL: {}", resourcePackUrl);

        // Get resource pack hash if configured
        String resourcePackHash = plugin.getConfigManager().getResourcePackHash();
        boolean prompt = plugin.getConfigManager().isResourcePackPrompt();
        boolean hasHash = resourcePackHash != null && !resourcePackHash.isEmpty();

        plugin.debug("CoinListener.onPlayerJoin() - Resource pack hash: {}, prompt: {}",
                hasHash ? "configured" : "not configured", prompt);

        if (hasHash) {
            plugin.getLogger().info("Resource pack hash verification enabled for " + player.getName());
        } else {
            plugin.getLogger().warning("Resource pack hash not configured - verification disabled for " + player.getName());
        }

        // Check if player is online before applying
        if (!player.isOnline()) {
            plugin.getLogger().warning("Player " + player.getName() + " is not online, skipping resource pack application");
            plugin.debug("CoinListener.onPlayerJoin() - Player offline check failed");
            return;
        }

        // Apply resource pack with a slight delay to ensure player is fully connected
        plugin.debug("CoinListener.onPlayerJoin() - Scheduling resource pack application in 20 ticks (1 second)");
        schedulePackSend(player, plugin, 20L, "CoinListener.onPlayerJoin()");
    }

    /**
     * Handles when a player quits the server.
     * Cleans up retry tracking data.
     *
     * @param event The PlayerQuitEvent
     */
    @EventHandler(priority = EventPriority.MONITOR)
    public void onPlayerQuit(PlayerQuitEvent event) {
        dropPlayerPackState(event.getPlayer().getUniqueId());
    }

    /**
     * Handles resource pack status events from players.
     * Tracks acceptance, decline, and failure statuses, and triggers retries as needed.
     *
     * Only events whose pack UUID is the COTR pack id are handled. Other plugins
     * (for example Werewolf) send their own packs; those status events must not
     * produce COTR logs, retries, or kicks.
     *
     * @param event The PlayerResourcePackStatusEvent
     */
    @EventHandler(priority = EventPriority.NORMAL)
    public void onResourcePackStatus(PlayerResourcePackStatusEvent event) {
        Player player = event.getPlayer();
        CoinOfTheRealmPlugin plugin = CoinOfTheRealmPlugin.getInstance();
        UUID playerId = player.getUniqueId();

        if (plugin == null) {
            return;
        }

        // Ignore status for any pack that is not Coin of the Realm's
        if (!CotrResourcePack.isCotrPack(event.getID())) {
            plugin.debug("CoinListener.onResourcePackStatus() - Ignoring status for pack id {} (not COTR)",
                    event.getID());
            return;
        }

        PlayerResourcePackStatusEvent.Status status = event.getStatus();
        String statusName = status.name();

        plugin.debug("CoinListener.onResourcePackStatus() - player={}, status={}", player.getName(), statusName);

        switch (status) {
            case ACCEPTED:
                plugin.getLogger().info("Player " + player.getName() + " accepted the resource pack");
                // Don't clear retry tracking yet - wait for SUCCESSFULLY_LOADED
                break;

            case DECLINED:
                plugin.getLogger().warning("Player " + player.getName() + " declined the resource pack");

                // Check if we should kick the player
                if (plugin.getConfigManager().isResourcePackKickOnDecline() &&
                        !plugin.getConfigManager().isResourcePackPrompt()) {
                    plugin.getLogger().info("Kicking " + player.getName() + " for declining mandatory resource pack");
                    plugin.getServer().getScheduler().runTask(plugin, () -> {
                        player.kick(Component.text("You must accept the resource pack to play on this server."));
                    });
                    return; // Don't retry if we're kicking
                }

                // Retry if enabled
                if (plugin.getConfigManager().getResourcePackMaxRetries() > 0) {
                    retryResourcePack(player);
                }
                break;

            case FAILED_DOWNLOAD:
                plugin.getLogger().warning("Player " + player.getName() + " failed to download the resource pack");

                // Retry if enabled
                if (plugin.getConfigManager().getResourcePackMaxRetries() > 0) {
                    retryResourcePack(player);
                }
                break;

            case SUCCESSFULLY_LOADED:
                plugin.getLogger().info("Player " + player.getName() + " successfully loaded the resource pack");
                // Clear retry tracking on successful load
                retryCounts.remove(playerId);
                lastRetryTimes.remove(playerId);
                packLoaded.put(playerId, true);
                break;

            default:
                plugin.debug("CoinListener.onResourcePackStatus() - Unhandled status: {}", statusName);
                break;
        }
    }

    /**
     * Re-sends the COTR pack to online players when {@code /cotr reload} changes
     * the URL or SHA-1 hash.
     *
     * The pack UUID stays the same across URL/hash updates, so the old COTR pack
     * is removed by that id and the new URL/hash is sent. Other plugins' packs
     * stay loaded because this never calls {@code clearResourcePacks()} and
     * send requests use {@code replace(false)}.
     *
     * Players do not need to rejoin to pick up new coin, bag, or purse icons.
     *
     * @param previousUrl  resource-pack URL before reload
     * @param previousHash resource-pack hash before reload
     */
    public void refreshOnlinePlayersAfterReload(@Nullable String previousUrl, @Nullable String previousHash) {
        CoinOfTheRealmPlugin plugin = CoinOfTheRealmPlugin.getInstance();
        if (plugin == null) {
            return;
        }

        String newUrl = plugin.getConfigManager().getResourcePackUrl();
        String newHash = plugin.getConfigManager().getResourcePackHash();
        boolean urlChanged = !Objects.equals(emptyIfNull(previousUrl), emptyIfNull(newUrl));
        boolean hashChanged = !Objects.equals(emptyIfNull(previousHash), emptyIfNull(newHash));
        if (!urlChanged && !hashChanged) {
            plugin.debug("CoinListener.refreshOnlinePlayersAfterReload() - URL and hash unchanged, skipping resend");
            return;
        }

        UUID oldId = CotrResourcePack.packId();
        plugin.getLogger().info("Resource pack URL or hash changed; refreshing COTR pack for online players");

        for (Player player : plugin.getServer().getOnlinePlayers()) {
            if (!player.isOnline()) {
                continue;
            }
            UUID playerId = player.getUniqueId();
            // Drop queued join/retry sends so they cannot fire after this refresh
            // and start a second prompt or retry cycle for the new pack.
            invalidatePendingSend(playerId);
            retryCounts.remove(playerId);
            lastRetryTimes.remove(playerId);
            packLoaded.remove(playerId);
            try {
                // Drop the previous COTR pack by its stable id, then send the new one.
                player.removeResourcePacks(oldId);
                if (newUrl != null && !newUrl.isEmpty()) {
                    sendCotrPack(player, plugin);
                }
            } catch (Exception e) {
                plugin.getLogger().log(java.util.logging.Level.SEVERE,
                        "Failed to refresh resource pack for " + player.getName(), e);
            }
        }
    }

    /**
     * Retries applying the resource pack to a player.
     * Uses exponential backoff and respects max retry limits.
     *
     * @param player The player to retry the resource pack for
     */
    private void retryResourcePack(Player player) {
        CoinOfTheRealmPlugin plugin = CoinOfTheRealmPlugin.getInstance();
        UUID playerId = player.getUniqueId();

        if (plugin == null) {
            return;
        }

        // Check if player is still online
        if (!player.isOnline()) {
            plugin.debug("CoinListener.retryResourcePack() - Player {} is offline, skipping retry", player.getName());
            dropPlayerPackState(playerId);
            return;
        }

        // Get current retry count
        int currentRetries = retryCounts.getOrDefault(playerId, 0);
        int maxRetries = plugin.getConfigManager().getResourcePackMaxRetries();

        // Check if we've exceeded max retries
        if (currentRetries >= maxRetries) {
            plugin.getLogger().warning("Player " + player.getName() + " exceeded max resource pack retry attempts (" + maxRetries + ")");
            retryCounts.remove(playerId);
            lastRetryTimes.remove(playerId);
            return;
        }

        // Calculate exponential backoff delay: delay * (2^retry_count)
        int baseDelay = plugin.getConfigManager().getResourcePackRetryDelay();
        long delayTicks = baseDelay * (1L << currentRetries); // 2^retry_count

        // Increment retry count
        currentRetries++;
        retryCounts.put(playerId, currentRetries);
        lastRetryTimes.put(playerId, System.currentTimeMillis());

        plugin.getLogger().info("Retrying resource pack for " + player.getName() + " (attempt " + currentRetries + "/" + maxRetries + ") in " + (delayTicks / 20) + " seconds");
        plugin.debug("CoinListener.retryResourcePack() - player={}, attempt={}/{}, delay={} ticks",
                player.getName(), currentRetries, maxRetries, delayTicks);

        // Schedule retry with exponential backoff
        schedulePackSend(player, plugin, delayTicks, "CoinListener.retryResourcePack()");
    }

    /**
     * Queues a COTR pack send and records the current generation token.
     *
     * If {@code /cotr reload} refreshes the pack before this task runs, the
     * token is invalidated and the task returns without sending again.
     *
     * @param player     the player to send the pack to
     * @param plugin     the plugin instance
     * @param delayTicks delay before sending
     * @param debugLabel caller name for debug logs
     */
    private void schedulePackSend(Player player, CoinOfTheRealmPlugin plugin, long delayTicks, String debugLabel) {
        UUID playerId = player.getUniqueId();
        cancelPendingTask(playerId);
        // Each queued send gets its own generation so a cancelled task cannot
        // share a token with the replacement send.
        int token = packSendTracker.invalidate(playerId);
        BukkitTask task = plugin.getServer().getScheduler().runTaskLater(plugin, () -> {
            pendingPackTasks.remove(playerId);
            if (!packSendTracker.isCurrent(playerId, token)) {
                plugin.debug("{} - Skipping stale pack send for {}", debugLabel, player.getName());
                return;
            }
            if (!player.isOnline()) {
                plugin.debug("{} - Player {} went offline before resource pack could be applied",
                        debugLabel, player.getName());
                dropPlayerPackState(playerId);
                return;
            }

            try {
                plugin.debug("{} - Applying resource pack to player {}", debugLabel, player.getName());
                sendCotrPack(player, plugin);
                plugin.debug("{} - Resource pack application initiated successfully for {}",
                        debugLabel, player.getName());
            } catch (Exception e) {
                plugin.getLogger().log(java.util.logging.Level.SEVERE,
                        "Failed to apply resource pack to " + player.getName(), e);
                plugin.debug("{} - Exception applying resource pack: {} - {}",
                        debugLabel, e.getClass().getSimpleName(), e.getMessage());
            }
        }, delayTicks);
        pendingPackTasks.put(playerId, task);
    }

    /**
     * Sends the COTR pack with Adventure's multi-pack API.
     *
     * {@code replace(false)} stacks this pack with any packs already on the
     * client. The pack UUID is {@link CotrResourcePack#PACK_ID}, so a later
     * URL or hash change replaces this pack rather than adding a second COTR
     * pack. An empty hash is sent as {@code ""} because Adventure rejects null.
     *
     * @param player the player to send the pack to
     * @param plugin the plugin instance
     */
    private void sendCotrPack(Player player, CoinOfTheRealmPlugin plugin) {
        String resourcePackUrl = plugin.getConfigManager().getResourcePackUrl();
        if (resourcePackUrl == null || resourcePackUrl.isEmpty()) {
            plugin.debug("CoinListener.sendCotrPack() - Resource pack URL not configured, skipping");
            return;
        }

        String hashHex = CotrResourcePack.adventureHash(plugin.getConfigManager().getResourcePackHash());
        if (!hashHex.isEmpty() && !CotrResourcePack.isValidSha1Hex(hashHex)) {
            plugin.getLogger().warning("Invalid resource pack hash format for " + player.getName()
                    + ", applying without verification");
            plugin.debug("CoinListener.sendCotrPack() - Hash format invalid, sending empty hash");
            hashHex = "";
        } else if (!hashHex.isEmpty()) {
            plugin.debug("CoinListener.sendCotrPack() - Applying resource pack with hash verification");
        } else {
            plugin.debug("CoinListener.sendCotrPack() - Applying resource pack without hash verification");
        }

        boolean prompt = plugin.getConfigManager().isResourcePackPrompt();
        boolean kickOnDecline = plugin.getConfigManager().isResourcePackKickOnDecline();
        // Keep the request optional so a decline still reaches this listener.
        // prompt only controls the prompt text; kick-on-decline is enforced below.
        boolean cfgRequired = CotrResourcePack.sendAsRequired(prompt, kickOnDecline);
        Component promptComponent = prompt
                ? Component.text("Coin of the Realm uses a resource pack for coin, bag, and purse icons.")
                : null;

        UUID packId = CotrResourcePack.packId();
        player.sendResourcePacks(ResourcePackRequest.resourcePackRequest()
                .packs(ResourcePackInfo.resourcePackInfo(packId, URI.create(resourcePackUrl), hashHex))
                .required(cfgRequired)
                .replace(false)
                .prompt(promptComponent)
                .build());
    }

    /**
     * Clears retry and load tracking for one player.
     *
     * @param playerId the player's UUID
     */
    private void clearPlayerTracking(UUID playerId) {
        retryCounts.remove(playerId);
        lastRetryTimes.remove(playerId);
        packLoaded.remove(playerId);
    }

    /**
     * Cancels pending sends and clears retry tracking for a player who left
     * or whose delayed send found them offline.
     *
     * @param playerId the player's UUID
     */
    private void dropPlayerPackState(UUID playerId) {
        invalidatePendingSend(playerId);
        clearPlayerTracking(playerId);
        packSendTracker.forget(playerId);
    }

    /**
     * Cancels a queued send and bumps the generation so a task that already
     * started cannot send after reload.
     *
     * @param playerId the player's UUID
     */
    private void invalidatePendingSend(UUID playerId) {
        cancelPendingTask(playerId);
        packSendTracker.invalidate(playerId);
    }

    private void cancelPendingTask(UUID playerId) {
        BukkitTask task = pendingPackTasks.remove(playerId);
        if (task != null) {
            task.cancel();
        }
    }

    private static String emptyIfNull(String value) {
        return value != null ? value : "";
    }
}
