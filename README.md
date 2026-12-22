# Discord voice bot — Railway deployment

This folder contains only the code and dependency files needed for the cloud bot. It contains no token.

In Railway, create a project from this GitHub repository. Set these service variables before deploying:

- `DISCORD_BOT_TOKEN`: your bot token, entered as a sealed secret if available
- `DISCORD_VOICE_CHANNEL_ID`: `1565035264185995428`

Do not add an HTTP domain. Keep one replica. The Dockerfile starts the bot and logs to the Railway deployment log. After the cloud log shows `Connected to voice channel 1565035264185995428`, stop and disable the local Windows scheduled task `Discord Voice Bot` to prevent two copies connecting.

Railway Free has $5 of monthly usage. An active Discord WebSocket can keep the service awake, but usage may exhaust the credit. Check Railway's usage dashboard during the first week.
