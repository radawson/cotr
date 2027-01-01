package org.clockworx.cotr.resourcepack;

import org.junit.jupiter.api.Test;

import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Unit tests for invalidating delayed COTR pack sends after reload.
 * These tests do not start a Paper server.
 */
class PackSendTrackerTest {

    @Test
    void scheduledSendIsCurrentUntilInvalidated() {
        PackSendTracker tracker = new PackSendTracker();
        UUID playerId = UUID.randomUUID();
        int scheduled = tracker.token(playerId);

        assertTrue(tracker.isCurrent(playerId, scheduled));

        int afterReload = tracker.invalidate(playerId);
        assertEquals(scheduled + 1, afterReload);
        assertFalse(tracker.isCurrent(playerId, scheduled));
        assertTrue(tracker.isCurrent(playerId, afterReload));
    }

    @Test
    void reloadDoesNotInvalidateAnotherPlayersSend() {
        PackSendTracker tracker = new PackSendTracker();
        UUID first = UUID.randomUUID();
        UUID second = UUID.randomUUID();
        int firstToken = tracker.token(first);
        int secondToken = tracker.token(second);

        tracker.invalidate(first);

        assertFalse(tracker.isCurrent(first, firstToken));
        assertTrue(tracker.isCurrent(second, secondToken));
    }

    @Test
    void forgetInvalidatesCapturedTokenAfterQuit() {
        PackSendTracker tracker = new PackSendTracker();
        UUID playerId = UUID.randomUUID();
        int scheduled = tracker.token(playerId);
        tracker.forget(playerId);
        assertFalse(tracker.isCurrent(playerId, scheduled));
    }
}
