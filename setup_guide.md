# Discord Music Bot Setup Guide

## Prerequisites

1. **Python 3.8+** installed on your system
2. **Java 17+** for running Lavalink
3. Discord Bot Token
4. Spotify API credentials
5. Genius API token

## Step 1: Install Dependencies

```bash
pip install -r requirements.txt
```

## Step 2: Set Up Lavalink

### Download Lavalink
1. Download the latest Lavalink.jar from: https://github.com/lavalink-devs/Lavalink/releases
2. Create a folder called `lavalink` and place the jar file there

### Download Required Plugins
Create a `plugins` folder inside your lavalink directory and download:

1. **YouTube Plugin**: https://github.com/lavalink-devs/youtube-source/releases/download/1.13.3/youtube-common-1.13.3.jar
2. **Spotify Plugin**: https://github.com/topi314/LavaSrc/releases/download/4.7.2/lavasrc-plugin-4.7.2.jar

### Create application.yml
Create an `application.yml` file in your lavalink folder:

```yaml
server:
  port: 2333
  
lavalink:
  server:
    password: "youshallnotpass"
    sources:
      youtube: true
      soundcloud: true
      spotify: true
      
plugins:
  youtube:
    enabled: true
  lavasrc:
    providers:
      - "ytsearch:%ISRC%"
      - "ytsearch:%QUERY%"
    sources:
      spotify: true
      youtube: true
    spotify:
      clientId: "YOUR_SPOTIFY_CLIENT_ID"
      clientSecret: "YOUR_SPOTIFY_CLIENT_SECRET"
```

### Start Lavalink
```bash
cd lavalink
java -jar Lavalink.jar
```

Keep this running while using the bot.

## Step 3: Get API Credentials

### Discord Bot Token
1. Go to https://discord.com/developers/applications
2. Create a new application
3. Go to "Bot" tab
4. Create a bot and copy the token
5. Enable "Message Content Intent"

### Spotify API
1. Go to https://developer.spotify.com/dashboard
2. Create an app
3. Copy Client ID and Client Secret

### Genius API
1. Go to https://genius.com/api-clients
2. Create an API client
3. Copy the access token

## Step 4: Create .env File

Create a `.env` file in the same directory as your bot:

```env
DISCORD_TOKEN=your_discord_bot_token_here
SPOTIFY_CLIENT_ID=your_spotify_client_id_here
SPOTIFY_CLIENT_SECRET=your_spotify_client_secret_here
GENIUS_API_TOKEN=your_genius_api_token_here
```

## Step 5: Invite Bot to Your Server

1. Go to Discord Developer Portal > OAuth2 > URL Generator
2. Select scopes: `bot`, `applications.commands`
3. Select bot permissions:
   - Send Messages
   - Connect
   - Speak
   - Use Voice Activity
   - Read Message History
4. Copy the generated URL and invite the bot

## Step 6: Run the Bot

```bash
python improved_discord_bot.py
```

## Commands

- `!play <song/url>` - Play a song or add to queue
- `!search <query>` - Search for tracks to play
- `!pause` - Pause the current track
- `!resume` - Resume playback
- `!skip` - Skip the current track
- `!queue` - Show the current queue
- `!nowplaying` or `!np` - Show current track info
- `!volume [level]` - Set or view volume (0-100)
- `!loop <track/queue/off>` - Set loop mode
- `!shuffle` - Shuffle the queue
- `!seek <seconds>` - Seek to specific time
- `!lyrics` - Get lyrics for current track
- `!disconnect` - Disconnect from voice channel
- `!help_music` - Show all commands

## Troubleshooting

### "Failed to connect to Lavalink"
- Make sure Lavalink is running on localhost:2333
- Check that Java 17+ is installed
- Verify application.yml configuration

### "No tracks found" for YouTube/Spotify
- Ensure plugins are downloaded and in the plugins folder
- Check Lavalink console for plugin loading messages
- Restart Lavalink after adding plugins

### "Missing environment variables"
- Check that .env file exists and has correct variable names
- Ensure no extra spaces around = signs in .env

### Bot doesn't respond
- Check bot has necessary permissions in Discord server
- Verify Message Content Intent is enabled
- Check console for error messages

## File Structure
```
your_bot_folder/
├── improved_discord_bot.py
├── requirements.txt
├── .env
├── setup_guide.md
└── lavalink/
    ├── Lavalink.jar
    ├── application.yml
    └── plugins/
        ├── youtube-common-1.13.3.jar
        └── lavasrc-plugin-4.7.2.jar
```

## Performance Tips

1. **Use SSD storage** for better audio streaming
2. **Stable internet connection** for consistent playback
3. **Keep Lavalink updated** for best compatibility
4. **Monitor resource usage** - Lavalink can be memory-intensive

That's it! Your Discord music bot should now be working properly.