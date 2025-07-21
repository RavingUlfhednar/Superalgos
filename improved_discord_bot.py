import os
import discord
from discord.ext import commands
from dotenv import load_dotenv
import wavelink
import spotipy
from spotipy.oauth2 import SpotifyClientCredentials
import random
import lyricsgenius
import asyncio
import logging
from typing import Optional

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load environment variables from .env file
script_dir = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(script_dir, '.env'))

# Retrieve secrets from .env
DISCORD_TOKEN = os.getenv('DISCORD_TOKEN')
SPOTIFY_CLIENT_ID = os.getenv('SPOTIFY_CLIENT_ID')
SPOTIFY_CLIENT_SECRET = os.getenv('SPOTIFY_CLIENT_SECRET')
GENIUS_API_TOKEN = os.getenv('GENIUS_API_TOKEN')

# Validate environment variables
required_vars = ['DISCORD_TOKEN', 'SPOTIFY_CLIENT_ID', 'SPOTIFY_CLIENT_SECRET', 'GENIUS_API_TOKEN']
missing_vars = [var for var in required_vars if not os.getenv(var)]

if missing_vars:
    logger.error(f"Missing environment variables: {', '.join(missing_vars)}")
    print(f"Please add the following variables to your .env file: {', '.join(missing_vars)}")
    exit(1)

# Set up Spotify and Genius clients with error handling
try:
    spotify = spotipy.Spotify(client_credentials_manager=SpotifyClientCredentials(
        client_id=SPOTIFY_CLIENT_ID, 
        client_secret=SPOTIFY_CLIENT_SECRET
    ))
    genius = lyricsgenius.Genius(GENIUS_API_TOKEN)
    logger.info("Successfully initialized Spotify and Genius clients")
except Exception as e:
    logger.error(f"Failed to initialize external APIs: {e}")
    spotify = None
    genius = None

# Configure Discord bot intents and initialize the bot
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix='!', intents=intents)

# Custom Player class with improved loop handling
class CustomPlayer(wavelink.Player):
    def __init__(self):
        super().__init__()
        self.loop_mode = "off"  # "track", "queue", or "off"

    async def on_track_end(self, track: wavelink.Playable, reason: str):
        """Handle what happens when a track ends"""
        try:
            if reason == "finished":
                if self.loop_mode == "track":
                    await self.play(track)
                elif self.loop_mode == "queue":
                    # Add the track back to the end of the queue
                    await self.queue.put_wait(track)
                    # Play next track if queue has songs
                    if not self.queue.is_empty:
                        next_track = self.queue.get()
                        await self.play(next_track)
                else:
                    # Normal mode - just play next song in queue
                    if not self.queue.is_empty:
                        next_track = self.queue.get()
                        await self.play(next_track)
        except Exception as e:
            logger.error(f"Error in on_track_end: {e}")

# Event - When the bot is ready and logged in
@bot.event
async def on_ready():
    logger.info(f'Bot is online! Logged in as {bot.user}')
    print(f'Bot is online! Logged in as {bot.user}')

# Error handling for commands
@bot.event
async def on_command_error(ctx, error):
    """Handle command errors gracefully"""
    if isinstance(error, commands.CommandOnCooldown):
        await ctx.send(f"⏰ Command on cooldown. Try again in {error.retry_after:.2f} seconds.")
    elif isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(f"❌ Missing required argument: {error.param}")
    elif isinstance(error, commands.BadArgument):
        await ctx.send(f"❌ Invalid argument provided.")
    else:
        logger.error(f"Error in command {ctx.command}: {error}")
        await ctx.send("❌ An error occurred while processing the command.")

# Async setup hook to connect to Lavalink node
async def setup_hook():
    """Connect to Lavalink node on bot startup"""
    try:
        node = wavelink.Node(uri="http://localhost:2333", password="youshallnotpass")
        await wavelink.Pool.connect(client=bot, nodes=[node])
        logger.info("✅ Connected to local Lavalink node!")
        print("✅ Connected to local Lavalink node!")
    except Exception as e:
        logger.error(f"❌ Failed to connect to local Lavalink node: {e}")
        print(f"❌ Failed to connect to local Lavalink node: {e}")
        print("Make sure Lavalink is running on localhost:2333")

bot.setup_hook = setup_hook

# Helper function to get Spotify track or playlist search queries
def get_spotify_searches(query: str) -> list:
    """Extract search queries from Spotify URLs"""
    searches = []
    if not spotify:
        return searches
    
    try:
        if 'spotify.com/track' in query:
            track_id = query.split('/')[-1].split('?')[0]
            track = spotify.track(track_id)
            searches.append(f"{track['name']} {track['artists'][0]['name']}")
        elif 'spotify.com/playlist' in query:
            playlist_id = query.split('/')[-1].split('?')[0]
            results = spotify.playlist_tracks(playlist_id)
            for item in results['items']:
                if item['track']:  # Check if track exists
                    track = item['track']
                    searches.append(f"{track['name']} {track['artists'][0]['name']}")
    except Exception as e:
        logger.error(f"Error processing Spotify URL: {e}")
    
    return searches

# Utility function to check if user is in voice channel
def ensure_voice_connection(ctx):
    """Check if user is in a voice channel"""
    if not ctx.author.voice:
        return False
    return True

# Play command with improved error handling
@bot.command()
@commands.cooldown(1, 3, commands.BucketType.user)
async def play(ctx, *, query: str):
    """Play a song or add it to the queue"""
    try:
        if not ensure_voice_connection(ctx):
            await ctx.send("🎵 You need to be in a voice channel to play music!")
            return

        # Connect to voice channel if not already connected
        if not ctx.voice_client:
            vc = await ctx.author.voice.channel.connect(cls=CustomPlayer)
        else:
            vc = ctx.voice_client

        # Get search queries from Spotify or use the provided query
        spotify_searches = get_spotify_searches(query)
        queries = spotify_searches if spotify_searches else [query]

        tracks_added = 0
        for q in queries:
            try:
                tracks = await wavelink.Playable.search(q)
                if not tracks:
                    await ctx.send(f"❌ No tracks found for: {q}")
                    continue

                track = tracks[0]
                if vc.playing:
                    await vc.queue.put_wait(track)
                    await ctx.send(f"➕ Added to queue: **{track.title}** by **{track.author}**")
                else:
                    await vc.play(track)
                    await ctx.send(f"🎵 Now playing: **{track.title}** by **{track.author}**")
                
                tracks_added += 1
            except Exception as e:
                logger.error(f"Error processing track {q}: {e}")
                await ctx.send(f"❌ Error processing: {q}")

        if tracks_added == 0:
            await ctx.send("❌ No tracks could be added!")

    except Exception as e:
        logger.error(f"Error in play command: {e}")
        await ctx.send("❌ An error occurred while trying to play music!")

# Pause command
@bot.command()
async def pause(ctx):
    """Pause the current track"""
    try:
        if ctx.voice_client and ctx.voice_client.playing:
            await ctx.voice_client.pause()
            await ctx.send("⏸️ Paused!")
        else:
            await ctx.send("❌ Nothing is currently playing!")
    except Exception as e:
        logger.error(f"Error in pause command: {e}")
        await ctx.send("❌ Error pausing playback!")

# Resume command
@bot.command()
async def resume(ctx):
    """Resume the current track"""
    try:
        if ctx.voice_client and ctx.voice_client.paused:
            await ctx.voice_client.resume()
            await ctx.send("▶️ Resumed!")
        else:
            await ctx.send("❌ Nothing is paused!")
    except Exception as e:
        logger.error(f"Error in resume command: {e}")
        await ctx.send("❌ Error resuming playback!")

# Skip command
@bot.command()
async def skip(ctx):
    """Skip the current track"""
    try:
        if ctx.voice_client and ctx.voice_client.playing:
            await ctx.voice_client.stop()
            await ctx.send("⏭️ Skipped!")
        else:
            await ctx.send("❌ Nothing is currently playing!")
    except Exception as e:
        logger.error(f"Error in skip command: {e}")
        await ctx.send("❌ Error skipping track!")

# Queue command with better formatting
@bot.command()
async def queue(ctx):
    """Display the current queue"""
    try:
        if not ctx.voice_client:
            await ctx.send("❌ I'm not connected to a voice channel!")
            return

        if ctx.voice_client.queue.is_empty:
            await ctx.send("📝 Queue is empty!")
            return

        # Show current song and queue
        embed = discord.Embed(title="🎵 Music Queue", color=0x00ff00)
        
        if ctx.voice_client.current:
            embed.add_field(
                name="🎵 Now Playing", 
                value=f"**{ctx.voice_client.current.title}** by **{ctx.voice_client.current.author}**",
                inline=False
            )

        # Show next 10 songs in queue
        queue_list = []
        for i, track in enumerate(ctx.voice_client.queue, 1):
            if i > 10:  # Limit to 10 songs to avoid embed size issues
                queue_list.append(f"... and {len(ctx.voice_client.queue) - 10} more")
                break
            queue_list.append(f"{i}. **{track.title}** by **{track.author}**")

        if queue_list:
            embed.add_field(
                name="📝 Up Next", 
                value="\n".join(queue_list),
                inline=False
            )

        await ctx.send(embed=embed)

    except Exception as e:
        logger.error(f"Error in queue command: {e}")
        await ctx.send("❌ Error displaying queue!")

# Disconnect command
@bot.command()
async def disconnect(ctx):
    """Disconnect from voice channel"""
    try:
        if ctx.voice_client:
            await ctx.voice_client.disconnect()
            await ctx.send("👋 Disconnected!")
        else:
            await ctx.send("❌ Not connected to a voice channel!")
    except Exception as e:
        logger.error(f"Error in disconnect command: {e}")
        await ctx.send("❌ Error disconnecting!")

# Volume command with better validation
@bot.command()
async def volume(ctx, level: Optional[int] = None):
    """Set or view the volume (0-100)"""
    try:
        if not ctx.voice_client:
            await ctx.send("❌ I'm not connected to a voice channel!")
            return

        if level is None:
            await ctx.send(f"🔊 Current volume: {ctx.voice_client.volume}%")
            return

        if not 0 <= level <= 100:
            await ctx.send("❌ Volume must be between 0 and 100!")
            return

        await ctx.voice_client.set_volume(level)
        await ctx.send(f"🔊 Volume set to {level}%!")

    except Exception as e:
        logger.error(f"Error in volume command: {e}")
        await ctx.send("❌ Error setting volume!")

# Loop command with per-guild tracking
@bot.command()
async def loop(ctx, mode: str):
    """Set loop mode: track, queue, or off"""
    try:
        if not ctx.voice_client:
            await ctx.send("❌ I'm not connected to a voice channel!")
            return

        if mode not in ["track", "queue", "off"]:
            await ctx.send("❌ Invalid loop mode. Use 'track', 'queue', or 'off'.")
            return

        ctx.voice_client.loop_mode = mode
        
        if mode == "off":
            await ctx.send("🔄 Loop disabled")
        elif mode == "track":
            await ctx.send("🔂 Looping current track")
        else:
            await ctx.send("🔁 Looping queue")

    except Exception as e:
        logger.error(f"Error in loop command: {e}")
        await ctx.send("❌ Error setting loop mode!")

# Shuffle command with proper queue handling
@bot.command()
async def shuffle(ctx):
    """Shuffle the current queue"""
    try:
        if not ctx.voice_client:
            await ctx.send("❌ I'm not connected to a voice channel!")
            return

        if ctx.voice_client.queue.is_empty:
            await ctx.send("❌ The queue is empty!")
            return

        # Convert queue to list, shuffle it, then rebuild queue
        queue_items = []
        while not ctx.voice_client.queue.is_empty:
            queue_items.append(ctx.voice_client.queue.get())
        
        random.shuffle(queue_items)
        
        for item in queue_items:
            await ctx.voice_client.queue.put_wait(item)

        await ctx.send("🔀 Queue shuffled!")

    except Exception as e:
        logger.error(f"Error in shuffle command: {e}")
        await ctx.send("❌ Error shuffling queue!")

# Seek command with better validation
@bot.command()
async def seek(ctx, seconds: int):
    """Seek to a specific time in the current track"""
    try:
        if not ctx.voice_client or not ctx.voice_client.current:
            await ctx.send("❌ Nothing is currently playing!")
            return

        if seconds < 0:
            await ctx.send("❌ Seek time cannot be negative!")
            return

        position = seconds * 1000  # Convert to milliseconds
        
        if position > ctx.voice_client.current.length:
            await ctx.send("❌ Seek time exceeds track length!")
            return

        await ctx.voice_client.seek(position)
        await ctx.send(f"⏩ Seeked to {seconds} seconds")

    except Exception as e:
        logger.error(f"Error in seek command: {e}")
        await ctx.send("❌ Error seeking in track!")

# Lyrics command with better error handling
@bot.command()
async def lyrics(ctx):
    """Get lyrics for the current track"""
    try:
        if not ctx.voice_client or not ctx.voice_client.current:
            await ctx.send("❌ Nothing is currently playing!")
            return

        if not genius:
            await ctx.send("❌ Lyrics service is not available!")
            return

        current_track = ctx.voice_client.current
        await ctx.send("🔍 Searching for lyrics...")

        song = genius.search_song(current_track.title, current_track.author)
        if song:
            lyrics = song.lyrics
            # Split lyrics into chunks if too long
            if len(lyrics) > 2000:
                for i in range(0, len(lyrics), 2000):
                    await ctx.send(f"```{lyrics[i:i+2000]}```")
            else:
                await ctx.send(f"```{lyrics}```")
        else:
            await ctx.send("❌ Lyrics not found for this track.")

    except Exception as e:
        logger.error(f"Error in lyrics command: {e}")
        await ctx.send("❌ Error retrieving lyrics!")

# Search command with improved user interaction
@bot.command()
@commands.cooldown(1, 5, commands.BucketType.user)
async def search(ctx, *, query: str):
    """Search for tracks and choose which one to play"""
    try:
        if not ensure_voice_connection(ctx):
            await ctx.send("🎵 You need to be in a voice channel to play music!")
            return

        tracks = await wavelink.Playable.search(query)
        if not tracks:
            await ctx.send("❌ No tracks found!")
            return

        # Create embed with search results
        embed = discord.Embed(title="🔍 Search Results", description=f"Results for: **{query}**", color=0x00ff00)
        
        for i, track in enumerate(tracks[:5], 1):
            embed.add_field(
                name=f"{i}. {track.title}",
                value=f"by **{track.author}**",
                inline=False
            )
        
        embed.set_footer(text="Type the number (1-5) of the track you want to play, or 'cancel' to cancel.")
        await ctx.send(embed=embed)

        # Wait for user's choice
        def check(m):
            return (m.author == ctx.author and m.channel == ctx.channel and 
                   (m.content.isdigit() and 1 <= int(m.content) <= 5) or m.content.lower() == 'cancel')

        try:
            choice = await bot.wait_for('message', check=check, timeout=30.0)
            
            if choice.content.lower() == 'cancel':
                await ctx.send("❌ Search cancelled!")
                return

            track = tracks[int(choice.content) - 1]
            
            # Connect and play
            if not ctx.voice_client:
                vc = await ctx.author.voice.channel.connect(cls=CustomPlayer)
            else:
                vc = ctx.voice_client

            if vc.playing:
                await vc.queue.put_wait(track)
                await ctx.send(f"➕ Added to queue: **{track.title}** by **{track.author}**")
            else:
                await vc.play(track)
                await ctx.send(f"🎵 Now playing: **{track.title}** by **{track.author}**")

        except asyncio.TimeoutError:
            await ctx.send("⏰ You took too long to choose! Search cancelled.")

    except Exception as e:
        logger.error(f"Error in search command: {e}")
        await ctx.send("❌ Error performing search!")

# Auto-disconnect when bot is alone
@bot.event
async def on_voice_state_update(member, before, after):
    """Auto-disconnect when bot is alone in voice channel"""
    try:
        if member == bot.user:
            return

        voice_channel = before.channel
        if voice_channel and bot.user in voice_channel.members:
            # Check if only bot is left
            human_members = [m for m in voice_channel.members if not m.bot]
            if len(human_members) == 0:
                # Wait a bit then disconnect if still alone
                await asyncio.sleep(60)  # Wait 1 minute
                if voice_channel and bot.user in voice_channel.members:
                    human_members = [m for m in voice_channel.members if not m.bot]
                    if len(human_members) == 0:
                        await voice_channel.guild.voice_client.disconnect()
                        logger.info(f"Auto-disconnected from {voice_channel.name} (no users)")

    except Exception as e:
        logger.error(f"Error in voice state update: {e}")

# Now playing command
@bot.command(aliases=['np'])
async def nowplaying(ctx):
    """Show information about the currently playing track"""
    try:
        if not ctx.voice_client or not ctx.voice_client.current:
            await ctx.send("❌ Nothing is currently playing!")
            return

        track = ctx.voice_client.current
        position = ctx.voice_client.position
        duration = track.length

        # Convert milliseconds to minutes:seconds format
        def format_time(ms):
            seconds = ms // 1000
            minutes = seconds // 60
            seconds = seconds % 60
            return f"{minutes}:{seconds:02d}"

        embed = discord.Embed(title="🎵 Now Playing", color=0x00ff00)
        embed.add_field(name="Track", value=track.title, inline=False)
        embed.add_field(name="Artist", value=track.author, inline=True)
        embed.add_field(name="Progress", value=f"{format_time(position)} / {format_time(duration)}", inline=True)
        
        if hasattr(ctx.voice_client, 'loop_mode'):
            embed.add_field(name="Loop Mode", value=ctx.voice_client.loop_mode.title(), inline=True)

        await ctx.send(embed=embed)

    except Exception as e:
        logger.error(f"Error in nowplaying command: {e}")
        await ctx.send("❌ Error getting track information!")

# Help command
@bot.command()
async def help_music(ctx):
    """Show all available music commands"""
    embed = discord.Embed(title="🎵 Music Bot Commands", color=0x00ff00)
    
    commands_list = [
        ("!play <song/url>", "Play a song or add to queue"),
        ("!search <query>", "Search for tracks to play"),
        ("!pause", "Pause the current track"),
        ("!resume", "Resume playback"),
        ("!skip", "Skip the current track"),
        ("!queue", "Show the current queue"),
        ("!nowplaying (!np)", "Show current track info"),
        ("!volume [level]", "Set or view volume (0-100)"),
        ("!loop <track/queue/off>", "Set loop mode"),
        ("!shuffle", "Shuffle the queue"),
        ("!seek <seconds>", "Seek to specific time"),
        ("!lyrics", "Get lyrics for current track"),
        ("!disconnect", "Disconnect from voice channel")
    ]
    
    for command, description in commands_list:
        embed.add_field(name=command, value=description, inline=False)
    
    await ctx.send(embed=embed)

# Run the bot with proper error handling
if __name__ == "__main__":
    try:
        bot.run(DISCORD_TOKEN)
    except Exception as e:
        logger.error(f"Failed to start bot: {e}")
        print(f"❌ Failed to start bot: {e}")