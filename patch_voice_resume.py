"""Make discord.py try voice Resume after an abnormal WebSocket close.

discord.py 2.7.1 treats close code 1006 as a full disconnect/rejoin. That
explicitly leaves the channel, resetting its session timer. The existing
4015 path attempts Resume without leaving first, which is also appropriate
when the voice WebSocket closes abnormally.
"""

from pathlib import Path

import discord
import discord.voice_state


def main():
    if discord.__version__ != '2.7.1':
        raise RuntimeError('Review voice resume patch for this discord.py version')

    path = Path(discord.voice_state.__file__)
    source = path.read_text(encoding='utf-8')
    old = 'if exc.code == 4015:'
    new = 'if exc.code in (1006, 4015):'
    if source.count(old) != 1:
        raise RuntimeError('Expected voice reconnect branch was not found exactly once')
    path.write_text(source.replace(old, new), encoding='utf-8')
    print('Enabled voice Resume attempt for WebSocket close code 1006')


if __name__ == '__main__':
    main()
