import asyncio
import json
import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path

import discord
from discord.ext import tasks

ROOT = Path(__file__).resolve().parent
log = logging.getLogger('voice_bot')


class VoiceBot(discord.Client):
    def __init__(self, channel_id):
        intents = discord.Intents.none()
        intents.guilds = True
        intents.voice_states = True
        super().__init__(intents=intents)
        self.channel_id = channel_id

    async def setup_hook(self):
        self.keep_connected.start()

    async def close(self):
        self.keep_connected.cancel()
        await super().close()

    @tasks.loop(seconds=60)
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
                if voice.channel.id != channel.id:
                    await voice.move_to(channel)
                return
            if voice:
                await voice.disconnect(force=True)
            await channel.connect(reconnect=True, timeout=30, self_deaf=True, self_mute=True)
            log.info('Connected to voice channel %s', channel.id)
        except (discord.DiscordException, OSError, asyncio.TimeoutError):
            log.exception('Voice connection failed; retrying in 60 seconds.')

    async def on_ready(self):
        log.info('Logged in as %s', self.user)


def main():
    handlers = [logging.StreamHandler()]
    if not os.getenv('DISCORD_BOT_TOKEN'):
        handlers.insert(0, RotatingFileHandler(ROOT / 'bot.log', maxBytes=2_000_000, backupCount=3))
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s: %(message)s',
                        handlers=handlers)
    try:
        if os.getenv('DISCORD_BOT_TOKEN'):
            token = os.environ['DISCORD_BOT_TOKEN'].strip()
            channel_id = int(os.environ['DISCORD_VOICE_CHANNEL_ID'])
        else:
            config = json.loads((ROOT / 'config.json').read_text(encoding='utf-8-sig'))
            token = config['token'].strip()
            channel_id = int(config['channel_id'])
        if not token or token == 'PASTE_BOT_TOKEN_HERE' or channel_id <= 0:
            raise ValueError('Missing configuration')
    except (OSError, ValueError, KeyError):
        log.error('Set DISCORD_BOT_TOKEN and DISCORD_VOICE_CHANNEL_ID, or run configure.ps1 for local setup.')
        return 2
    try:
        VoiceBot(channel_id).run(token, reconnect=True, log_handler=None)
    except discord.LoginFailure:
        log.error('Discord rejected the bot token. Run configure.ps1 again.')
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
