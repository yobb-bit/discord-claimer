import os, time, random
import discord

intents = discord.Intents.default()
intents.message_content = True
client = discord.Client(intents=intents)


class VerifyModal(discord.ui.Modal, title="Confirm your claim"):
    def __init__(self, expected_code: str):
        super().__init__()
        self.expected_code = expected_code
        self.code_input = discord.ui.TextInput(
            label="Type the 2-digit code shown above *",
            placeholder="e.g. 95",
            min_length=2,
            max_length=2,
            required=True,
        )
        self.add_item(self.code_input)

    async def on_submit(self, interaction: discord.Interaction):
        if self.code_input.value == self.expected_code:
            await interaction.response.send_message("✅ Code verified! Order confirmed.", ephemeral=True)
        else:
            await interaction.response.send_message("❌ Wrong code.", ephemeral=True)


class VerifyView(discord.ui.View):
    def __init__(self, code: str):
        super().__init__(timeout=None)
        self.code = code
        btn = discord.ui.Button(label="Enter code", style=discord.ButtonStyle.blurple)
        btn.callback = self.on_click
        self.add_item(btn)

    async def on_click(self, interaction: discord.Interaction):
        await interaction.response.send_modal(VerifyModal(self.code))


class ClaimView(discord.ui.View):
    def __init__(self, label="Claim Order"):
        super().__init__(timeout=None)
        self.posted_at = time.time()
        btn = discord.ui.Button(label=label, style=discord.ButtonStyle.green)
        btn.callback = self.on_click
        self.add_item(btn)

    async def on_click(self, interaction: discord.Interaction):
        ms = (time.time() - self.posted_at) * 1000
        btn = self.children[0]
        btn.disabled = True
        btn.label = "Order Claimed"
        await interaction.response.edit_message(view=self)
        print(f"CLAIMED by {interaction.user} after {ms:.0f} ms", flush=True)

        # Step 2: Send code message with Enter code button
        code = f"{random.randint(10, 99):02d}"
        embed = discord.Embed(
            description=f"Enter code **{code}**.",
        )
        await interaction.channel.send(embed=embed, view=VerifyView(code))


@client.event
async def on_ready():
    print(f"bot online as {client.user}")


@client.event
async def on_message(message):
    if message.author.bot or not message.content.startswith("!offer"):
        return
    # usage: !offer 5.00 Emberbow | Murder Mystery 2
    rest = message.content[len("!offer"):].strip()
    payout, _, rest = rest.partition(" ")
    item, _, game = rest.partition("|")
    item = item.strip() or "Test Item"
    game = game.strip() or "Steal a Brainrot"
    amount = f"${float(payout):.2f}"
    embed = discord.Embed(
        title="New offer!",
        description=f"**{game}**\n1x {item} ({amount})\n\n**Payout**\n{amount}",
    )
    await message.channel.send(embed=embed, view=ClaimView())


client.run(os.environ["BOT_TOKEN"])