package org.clockworx.cotr.item;

import org.bukkit.configuration.file.YamlConfiguration;
import org.clockworx.cotr.CoinOfTheRealmPlugin;
import org.jetbrains.annotations.NotNull;
import org.jetbrains.annotations.Nullable;

import java.io.File;
import java.io.IOException;
import java.security.SecureRandom;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

/**
 * PurseLedger - Server-side record of every purse the plugin has issued.
 *
 * Each purse stores a unique id, the current amount, and a nonce that
 * increments on every mutation. Creative clones copy the item PDC, but after
 * the original purse is used the clone's nonce no longer matches the ledger
 * and the clone is treated as empty. The HMAC secret lives in
 * {@code purse-secret.key} so signatures cannot be forged from the item alone.
 */
public class PurseLedger {

    /**
     * Snapshot of a ledger row.
     *
     * @param amount coins the plugin last wrote
     * @param nonce  mutation counter
     */
    public record Entry(int amount, int nonce) {
    }

    private final CoinOfTheRealmPlugin plugin;
    private final File ledgerFile;
    private final File secretFile;
    private final Map<String, Entry> entries = new ConcurrentHashMap<>();
    private PurseSigner signer;

    /**
     * Creates a ledger bound to the plugin data folder.
     *
     * @param plugin plugin instance
     */
    public PurseLedger(@NotNull CoinOfTheRealmPlugin plugin) {
        this.plugin = plugin;
        this.ledgerFile = new File(plugin.getDataFolder(), "purses.yml");
        this.secretFile = new File(plugin.getDataFolder(), "purse-secret.key");
    }

    /**
     * Loads the HMAC secret and any previously issued purses.
     */
    public void load() {
        this.signer = new PurseSigner(loadOrCreateSecret());
        entries.clear();
        if (!ledgerFile.exists()) {
            return;
        }
        YamlConfiguration yaml = YamlConfiguration.loadConfiguration(ledgerFile);
        var section = yaml.getConfigurationSection("purses");
        if (section == null) {
            return;
        }
        for (String id : section.getKeys(false)) {
            int amount = section.getInt(id + ".amount", 0);
            int nonce = section.getInt(id + ".nonce", 1);
            entries.put(id, new Entry(amount, nonce));
        }
        plugin.getLogger().info("Loaded " + entries.size() + " coin purse ledger entries");
    }

    /**
     * Writes the ledger to disk.
     */
    public synchronized void save() {
        YamlConfiguration yaml = new YamlConfiguration();
        for (Map.Entry<String, Entry> entry : entries.entrySet()) {
            yaml.set("purses." + entry.getKey() + ".amount", entry.getValue().amount());
            yaml.set("purses." + entry.getKey() + ".nonce", entry.getValue().nonce());
        }
        try {
            yaml.save(ledgerFile);
        } catch (IOException e) {
            plugin.getLogger().severe("Failed to save purse ledger: " + e.getMessage());
        }
    }

    /**
     * @return the signer that uses the server secret
     */
    @NotNull
    public PurseSigner getSigner() {
        if (signer == null) {
            load();
        }
        return signer;
    }

    /**
     * Issues a new purse id and records an empty purse.
     *
     * @return the new id
     */
    @NotNull
    public synchronized String issueEmptyPurse() {
        String id = UUID.randomUUID().toString();
        entries.put(id, new Entry(0, 1));
        save();
        return id;
    }

    /**
     * Looks up a purse.
     *
     * @param purseId unique id
     * @return the ledger row, or null if unknown
     */
    @Nullable
    public Entry get(@NotNull String purseId) {
        return entries.get(purseId);
    }

    /**
     * Records a mutation. The nonce always increases so older clones fail
     * the next authenticity check.
     *
     * @param purseId unique id
     * @param amount  new stored amount
     * @return the updated row
     */
    @NotNull
    public synchronized Entry update(@NotNull String purseId, int amount) {
        Entry current = entries.get(purseId);
        int nonce = current == null ? 1 : current.nonce() + 1;
        Entry next = new Entry(amount, nonce);
        entries.put(purseId, next);
        save();
        return next;
    }

    /**
     * Registers a purse that has a valid signature but is missing from the
     * ledger, for example after restoring items from a backup. The first
     * authentic copy wins; later copies with the same id are clones.
     *
     * @param purseId unique id
     * @param amount  signed amount
     * @param nonce   signed nonce
     * @return true if this call created the ledger row
     */
    public synchronized boolean registerIfAbsent(@NotNull String purseId, int amount, int nonce) {
        if (entries.containsKey(purseId)) {
            return false;
        }
        entries.put(purseId, new Entry(amount, nonce));
        save();
        return true;
    }

    private byte[] loadOrCreateSecret() {
        try {
            if (secretFile.exists()) {
                String hex = java.nio.file.Files.readString(secretFile.toPath()).trim();
                return java.util.HexFormat.of().parseHex(hex);
            }
            byte[] secret = new byte[32];
            new SecureRandom().nextBytes(secret);
            plugin.getDataFolder().mkdirs();
            java.nio.file.Files.writeString(secretFile.toPath(), java.util.HexFormat.of().formatHex(secret));
            return secret;
        } catch (Exception e) {
            plugin.getLogger().severe("Failed to load purse secret, generating an in-memory key: " + e.getMessage());
            byte[] secret = new byte[32];
            new SecureRandom().nextBytes(secret);
            return secret;
        }
    }
}
