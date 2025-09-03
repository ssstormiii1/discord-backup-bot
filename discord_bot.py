import discord
from discord.ext import commands
import asyncio
from datetime import datetime, timedelta
import os

# Bot configuration - Replace these with your actual IDs
EMBED_CHANNEL_ID = None  # Channel where the embed button will be posted (you'll provide this)
BACKUP_REQUESTS_CHANNEL_ID = None  # Channel where backup requests will be sent (you'll provide this)
BACKUP_ROLE_ID = None  # Role ID to ping for backup requests (you'll provide this)
COOLDOWN_MINUTES = 15

# You can set these via environment variables or directly in code
# Get IDs from environment variables if available
EMBED_CHANNEL_ID = os.getenv('EMBED_CHANNEL_ID')
BACKUP_REQUESTS_CHANNEL_ID = os.getenv('BACKUP_REQUESTS_CHANNEL_ID') 
BACKUP_ROLE_ID = os.getenv('BACKUP_ROLE_ID')

# Store user cooldowns
user_cooldowns = {}

class BackupRequestModal(discord.ui.Modal):
    def __init__(self):
        super().__init__(title="Backup Request", timeout=300)
        
        # Add form fields
        self.battlegrounds_game = discord.ui.TextInput(
            label="In which battlegrounds game do you need help?",
            placeholder="Enter the game name...",
            required=True,
            max_length=100
        )
        
        self.people_count = discord.ui.TextInput(
            label="How many people are against you?",
            placeholder="Enter number of opponents...",
            required=True,
            max_length=20
        )
        
        self.clan_or_randoms = discord.ui.TextInput(
            label="Is it a clan or randoms?",
            placeholder="Clan or Randoms?",
            required=True,
            max_length=50
        )
        
        self.server_code = discord.ui.TextInput(
            label="Server code/profile link?",
            placeholder="Enter server code or profile link...",
            required=True,
            style=discord.TextStyle.paragraph,
            max_length=200
        )
        
        # Add all fields to modal
        for item in [self.battlegrounds_game, self.people_count, self.clan_or_randoms, self.server_code]:
            self.add_item(item)

    async def on_submit(self, interaction: discord.Interaction):
        # Find the backup requests channel
        if not interaction.guild:
            await interaction.response.send_message("❌ This command must be used in a server!", ephemeral=True)
            return
            
        # Get backup requests channel by ID
        if not BACKUP_REQUESTS_CHANNEL_ID:
            await interaction.response.send_message("❌ Backup requests channel not configured!", ephemeral=True)
            return
            
        channel = interaction.guild.get_channel(int(BACKUP_REQUESTS_CHANNEL_ID))
        if not channel or not isinstance(channel, discord.TextChannel):
            await interaction.response.send_message("❌ Backup requests channel not found!", ephemeral=True)
            return
        
        # Find the backup role by ID
        role = None
        if BACKUP_ROLE_ID:
            role = interaction.guild.get_role(int(BACKUP_ROLE_ID))
        role_mention = role.mention if role else "@BackupRole"
        
        # Create embed for backup request
        embed = discord.Embed(
            title="🚨 Backup Requested!",
            color=discord.Color.red(),
            timestamp=datetime.utcnow()
        )
        
        embed.add_field(name="🎮 Game", value=self.battlegrounds_game.value, inline=True)
        embed.add_field(name="👥 Opponents", value=self.people_count.value, inline=True)
        embed.add_field(name="🏴‍☠️ Type", value=self.clan_or_randoms.value, inline=True)
        embed.add_field(name="🔗 Server/Profile", value=self.server_code.value, inline=False)
        embed.set_footer(text=f"Requested by {interaction.user.display_name}", icon_url=interaction.user.display_avatar.url)
        
        # Send backup request message
        await channel.send(f"{role_mention} 🚨 Backup Requested!", embed=embed)
        
        # Update user cooldown
        user_cooldowns[interaction.user.id] = datetime.utcnow()
        
        # Reply to user
        await interaction.response.send_message("✅ Backup request sent!", ephemeral=True)

class BackupRequestView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
    
    @discord.ui.button(
        label="Request Backup", 
        style=discord.ButtonStyle.danger, 
        emoji="🚨",
        custom_id="backup_request_button"
    )
    async def backup_request(self, interaction: discord.Interaction, button: discord.ui.Button):
        user_id = interaction.user.id
        current_time = datetime.utcnow()
        
        # Check cooldown
        if user_id in user_cooldowns:
            last_request = user_cooldowns[user_id]
            time_passed = current_time - last_request
            cooldown_duration = timedelta(minutes=COOLDOWN_MINUTES)
            
            if time_passed < cooldown_duration:
                remaining_time = cooldown_duration - time_passed
                minutes_left = int(remaining_time.total_seconds() / 60) + 1
                await interaction.response.send_message(
                    f"🚫 You just called backup! You can request again in {minutes_left} minutes.",
                    ephemeral=True
                )
                return
        
        # Show modal if not on cooldown
        modal = BackupRequestModal()
        await interaction.response.send_modal(modal)

class DiscordBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = False  # Don't need privileged intent
        super().__init__(command_prefix='!', intents=intents)
    
    async def setup_hook(self):
        # Add persistent view
        self.add_view(BackupRequestView())
        print("Bot setup completed!")
    
    async def on_ready(self):
        print(f'{self.user} has connected to Discord!')
        print(f'Bot is in {len(self.guilds)} guilds')
        
        # Post the backup request embed in the channel
        await self.post_backup_embed()
    
    @commands.command(name='setup')
    async def setup_embed(self, ctx):
        """Manual command to post the backup embed"""
        await self.post_backup_embed()
        await ctx.send("✅ Attempted to post backup embed!")
    
    async def post_backup_embed(self):
        # Check if embed channel is configured
        if not EMBED_CHANNEL_ID:
            print("❌ EMBED_CHANNEL_ID not configured. Please set the channel ID where you want the embed posted.")
            return
            
        for guild in self.guilds:
            # Get the embed channel by ID
            channel = guild.get_channel(int(EMBED_CHANNEL_ID))
            if not channel or not isinstance(channel, discord.TextChannel):
                print(f"Embed channel with ID {EMBED_CHANNEL_ID} not found in guild '{guild.name}'")
                continue
            
            # Try to delete old messages (skip if no permission)
            try:
                deleted_count = 0
                async for message in channel.history(limit=10):
                    if message.author == self.user:
                        await message.delete()
                        deleted_count += 1
                        await asyncio.sleep(0.5)
                if deleted_count > 0:
                    print(f"Deleted {deleted_count} old messages in {channel.name}")
            except discord.errors.Forbidden:
                print(f"No permission to delete messages in {channel.name} - continuing anyway")
            except Exception as e:
                print(f"Error deleting messages: {e} - continuing anyway")
            
            # Create the main backup request embed
            embed = discord.Embed(
                title="Request Backup",
                description="Press the button below to request backup!",
                color=discord.Color.red()
            )
            
            # Add thumbnail image (moved from footer)
            embed.set_thumbnail(
                url="https://cdn.discordapp.com/attachments/1343330913160921113/1412545650444341298/IMG_4326.jpg"
            )
            
            # Create view with button
            view = BackupRequestView()
            
            # Send the embed with button
            try:
                await channel.send(embed=embed, view=view)
                print(f"✅ Backup request embed posted successfully in {guild.name}#{channel.name}")
            except discord.errors.Forbidden as e:
                print(f"❌ Permission denied sending embed to {guild.name}#{channel.name}: {e}")
                print(f"   Bot needs 'Send Messages' and 'Embed Links' permissions in channel {channel.name}")
            except Exception as e:
                print(f"❌ Error sending embed to {guild.name}#{channel.name}: {e}")

# Create bot instance
bot = DiscordBot()

if __name__ == "__main__":
    # Get token from environment variable
    token = os.getenv('DISCORD_TOKEN')
    if not token:
        print("❌ DISCORD_TOKEN environment variable not set!")
        print("Please set your Discord bot token using the secrets manager.")
        exit(1)
    
    try:
        bot.run(token)
    except discord.LoginFailure:
        print("❌ Invalid Discord token!")
    except Exception as e:
        print(f"❌ Error starting bot: {e}")