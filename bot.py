import asyncio
import logging
import os

import discord
from discord.ext import tasks
from discord.gateway import DiscordVoiceWebSocket
from discord.voice_state import ConnectionFlowState, VoiceConnectionState

log = logging.getLogger('voice_bot')
RECONNECT_GRACE_SECONDS = 30


class ResumeVoiceConnectionState(VoiceConnectionState):
    async def _connect(self, reconnect, timeout, self_deaf, self_mute, resume):
        if not resume:
            return await super()._connect(reconnect, timeout, self_deaf, self_mute, resume)

        # A voice Resume reopens only the voice WebSocket. Repeating the normal
        # voice state and UDP handshake leaves the session waiting for updates
        # that Discord does not send during Resume.
        previous_ws = self.ws
        resumed = asyncio.Event()
        new_ws = None

        async def resume_hook(ws, message):
            if self.hook:
                await self.hook(ws, message)
            if message['op'] == ws.RESUMED:
                resumed.set()

        try:
            new_ws = await DiscordVoiceWebSocket.from_connection_state(
                self, resume=True, hook=resume_hook, seq_ack=previous_ws.seq_ack
            )
            async with asyncio.timeout(10):
                while not resumed.is_set():
                    await new_ws.poll_event()
        except Exception as exc:
            if new_ws is not None:
                try:
                    await new_ws.close()
                except Exception:
                    log.debug('Could not close the failed voice WebSocket.', exc_info=True)
            log.warning('Voice Resume failed (%s); a fresh connection is required.', type(exc).__name__)
            raise asyncio.TimeoutError from exc

        self.ws = new_ws
        self.state = ConnectionFlowState.connected
        try:
            await previous_ws.close()
        except Exception:
            log.debug('Could not close the previous voice WebSocket.', exc_info=True)
        log.info('Voice WebSocket resumed without leaving the channel.')


class ResumeVoiceClient(discord.VoiceClient):
    def create_connection_state(self):
        return ResumeVoiceConnectionState(self)


class VoiceBot(discord.Client):
    def __init__(self, channel_id):
        intents = discord.Intents.none()
        intents.guilds = True
        intents.voice_states = True
        super().__init__(intents=intents)
        self.channel_id = channel_id
        self.disconnected_voice = None
        self.disconnected_since = None

    async def setup_hook(self):
        self.keep_connected.start()

    async def close(self):
        self.keep_connected.cancel()
        await super().close()

    @tasks.loop(seconds=10)
    async def keep_connected(self):
        await self.wait_until_ready()
        try:
            channel = self.get_channel(self.channel_id)
            if not isinstance(channel, discord.VoiceChannel):
                log.error('Voice channel unavailable. Check the ID, bot invitation and View Channel permission.')
                return
            permissions = channel.permissions_for(channel.guild.me)
            if not permissions.view_channel or not permissions.connect:
                log.error('The bot needs View Channel and Connect permissions.')
                return
            voice = channel.guild.voice_client
            if voice and voice.is_connected():
                self.disconnected_voice = None
                self.disconnected_since = None
                if voice.channel.id != channel.id:
                    await voice.move_to(channel)
                return
            if voice:
                now = asyncio.get_running_loop().time()
                if self.disconnected_voice is not voice:
                    self.disconnected_voice = voice
                    self.disconnected_since = now
                    log.warning('Voice connection interrupted; allowing Discord to resume it.')
                    return
                if now - self.disconnected_since < RECONNECT_GRACE_SECONDS:
                    return
                log.warning('Voice connection did not resume; starting a fresh connection.')
                await voice.disconnect(force=True)
            self.disconnected_voice = None
            self.disconnected_since = None
            await channel.connect(cls=ResumeVoiceClient, reconnect=True, timeout=30,
                                  self_deaf=True, self_mute=True)
            log.info('Connected to voice channel %s', channel.id)
        except (discord.DiscordException, OSError, asyncio.TimeoutError):
            log.exception('Voice connection failed; retrying in 10 seconds.')

    async def on_ready(self):
        log.info('Logged in as %s', self.user)


def main():
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s: %(message)s',
                        handlers=[logging.StreamHandler()])
    try:
        token = os.environ['DISCORD_BOT_TOKEN'].strip()
        channel_id = int(os.environ['DISCORD_VOICE_CHANNEL_ID'])
        if not token or token == 'PASTE_BOT_TOKEN_HERE' or channel_id <= 0:
            raise ValueError('Missing configuration')
    except (ValueError, KeyError):
        log.error('Railway needs service variables DISCORD_BOT_TOKEN and DISCORD_VOICE_CHANNEL_ID.')
        return 2
    try:
        VoiceBot(channel_id).run(token, reconnect=True, log_handler=None)
    except discord.LoginFailure:
        log.error('Discord rejected the bot token. Run configure.ps1 again.')
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
