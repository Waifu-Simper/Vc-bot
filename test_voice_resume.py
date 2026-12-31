import asyncio
import threading
import unittest
from unittest.mock import patch

from discord.gateway import DiscordVoiceWebSocket
from discord.voice_state import ConnectionFlowState

from bot import ResumeVoiceConnectionState


class FakeVoiceWebSocket:
    RESUMED = 9

    def __init__(self, seq_ack=0, event=None):
        self.seq_ack = seq_ack
        self.event = event
        self.closed = False

    async def poll_event(self):
        if isinstance(self.event, Exception):
            raise self.event
        await self.hook(self, {'op': self.event})

    async def close(self):
        self.closed = True


def make_state():
    state = object.__new__(ResumeVoiceConnectionState)
    state.ws = FakeVoiceWebSocket(seq_ack=42)
    state.hook = None
    state._state = ConnectionFlowState.connected
    state._state_event = asyncio.Event()
    state._connected = threading.Event()
    state._connected.set()
    return state


class VoiceResumeTests(unittest.IsolatedAsyncioTestCase):
    async def test_success_preserves_voice_connection(self):
        state = make_state()
        old_ws = state.ws
        new_ws = FakeVoiceWebSocket(event=9)

        async def connect(_state, *, resume, hook, seq_ack):
            self.assertIs(_state, state)
            self.assertTrue(resume)
            self.assertEqual(seq_ack, 42)
            new_ws.hook = hook
            return new_ws

        with patch.object(DiscordVoiceWebSocket, 'from_connection_state', side_effect=connect):
            await state._connect(True, 30, True, True, True)

        self.assertIs(state.ws, new_ws)
        self.assertTrue(state.is_connected())
        self.assertTrue(old_ws.closed)
        self.assertFalse(new_ws.closed)

    async def test_rejected_resume_uses_fresh_connection_fallback(self):
        state = make_state()
        old_ws = state.ws
        new_ws = FakeVoiceWebSocket(event=RuntimeError('session rejected'))

        async def connect(_state, *, resume, hook, seq_ack):
            new_ws.hook = hook
            return new_ws

        with patch.object(DiscordVoiceWebSocket, 'from_connection_state', side_effect=connect):
            with self.assertRaises(asyncio.TimeoutError):
                await state._connect(True, 30, True, True, True)

        self.assertIs(state.ws, old_ws)
        self.assertFalse(old_ws.closed)
        self.assertTrue(new_ws.closed)


if __name__ == '__main__':
    unittest.main()
