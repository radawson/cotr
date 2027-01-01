package org.clockworx.cotr.resourcepack;

import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Unit tests for COTR pack-id stability and resource-pack status filtering.
 * These tests do not start a Paper server.
 */
class CotrResourcePackTest {

    @Test
    void packIdIsStableNameUuidOfFixedKey() {
        UUID expected = UUID.nameUUIDFromBytes("coinoftherealm:pack".getBytes(StandardCharsets.UTF_8));
        assertEquals(expected, CotrResourcePack.PACK_ID);
        assertEquals(expected, CotrResourcePack.packId());
        assertEquals(CotrResourcePack.packId(), CotrResourcePack.packId());
        assertEquals("coinoftherealm:pack", CotrResourcePack.PACK_KEY);
    }

    @Test
    void packIdDoesNotDependOnDownloadUrl() {
        UUID urlDerived = UUID.nameUUIDFromBytes(
                "https://example.com/cotr-resources.zip".getBytes(StandardCharsets.UTF_8));
        assertNotEquals(urlDerived, CotrResourcePack.PACK_ID);
    }

    @Test
    void statusFilterAcceptsOnlyCotrPackId() {
        assertTrue(CotrResourcePack.isCotrPack(CotrResourcePack.PACK_ID));
        assertFalse(CotrResourcePack.isCotrPack(UUID.randomUUID()));
        assertFalse(CotrResourcePack.isCotrPack(UUID.nameUUIDFromBytes(
                "werewolf:pack".getBytes(StandardCharsets.UTF_8))));
        assertFalse(CotrResourcePack.isCotrPack(null));
    }

    @Test
    void adventureHashUsesEmptyStringWhenUnset() {
        assertEquals("", CotrResourcePack.adventureHash(null));
        assertEquals("", CotrResourcePack.adventureHash(""));
        assertEquals("", CotrResourcePack.adventureHash("   "));
        assertEquals("47f2dbd8c81f945077c2b6ad57a231ecda2eeb79",
                CotrResourcePack.adventureHash("47f2dbd8c81f945077c2b6ad57a231ecda2eeb79"));
    }

    @Test
    void sha1HexValidationAcceptsFortyHexDigits() {
        assertTrue(CotrResourcePack.isValidSha1Hex("47f2dbd8c81f945077c2b6ad57a231ecda2eeb79"));
        assertTrue(CotrResourcePack.isValidSha1Hex("47F2DBD8C81F945077C2B6AD57A231ECDA2EEB79"));
        assertFalse(CotrResourcePack.isValidSha1Hex(""));
        assertFalse(CotrResourcePack.isValidSha1Hex("not-a-hash"));
        assertFalse(CotrResourcePack.isValidSha1Hex("47f2dbd8c81f945077c2b6ad57a231ecda2eeb7"));
        assertFalse(CotrResourcePack.isValidSha1Hex(null));
    }

    @Test
    void packRequestStaysOptionalSoDeclineRetriesStillRun() {
        assertFalse(CotrResourcePack.sendAsRequired(true, false));
        assertFalse(CotrResourcePack.sendAsRequired(true, true));
        assertFalse(CotrResourcePack.sendAsRequired(false, false));
        assertFalse(CotrResourcePack.sendAsRequired(false, true));
    }
}
