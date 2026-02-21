import discord
from discord.ext import commands
from discord import ui
import aiosqlite
import asyncio
import datetime

# --- CONFIGURATION ---
TOKEN = "MTQ3NDY5ODgzOTc2MzE5Mzk5Nw.GO6Exi.lx1Fy0kOCSyu7og3C1ozMvnoWuTdIXBLCSu4MQ"

class SintexBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.all()
        super().__init__(command_prefix="!", intents=intents, help_command=None)

    async def setup_hook(self):
        async with aiosqlite.connect("shop.db") as db:
            await db.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, balance REAL DEFAULT 0)")
            await db.execute("CREATE TABLE IF NOT EXISTS products (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, price REAL)")
            await db.execute("CREATE TABLE IF NOT EXISTS inventory (id INTEGER PRIMARY KEY AUTOINCREMENT, prod_id INTEGER, key_text TEXT)")
            await db.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)")
            
            defaults = [
                ('shop_name', '𝗦𝗬𝗡𝗧𝗘𝗫 𝗦𝗧𝗢𝗡𝗘'),
                ('bank_info', '🏦 ธนาคาร: ยังไม่ได้ตั้งค่า\n🔢 เลขบัญชี: -\n👤 ชื่อบัญชี: -'),
                ('banner_url', 'https://i.giphy.com/media/v1.Y2lkPTc5MGI3NjExNHJueWJ3ZzRyeHByZzRxeHByZzRxeHByZzRxeHByZzRxeHByZyZlcD12MV9pbnRlcm5hbF9naWZfYnlfaWQmY3Q9Zw/3o7TKMGpxxZ29V5u6g/giphy.gif')
            ]
            for k, v in defaults:
                await db.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))
            await db.commit()
        print(f"✅ SINTEX ULTIMATE: Professional System Online")

bot = SintexBot()

# --- [ UI: PROFESSIONAL TICKET ] ---
class TicketView(ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @ui.button(label="🔒 Close Ticket", style=discord.ButtonStyle.danger, custom_id="ticket:close")
    async def close(self, itn: discord.Interaction, btn: ui.Button):
        await itn.response.send_message("`⌛` ห้องนี้จะถูกลบภายใน 5 วินาที...")
        await asyncio.sleep(5)
        await itn.channel.delete()

# --- [ UI: MODALS ] ---
class MoneyModal(ui.Modal):
    def __init__(self, mode):
        title = "💰 Add Balance" if mode == "+" else "💸 Remove Balance"
        super().__init__(title=title)
        self.mode = mode
        self.uid = ui.TextInput(label="User ID", placeholder="Discord ID...")
        self.amt = ui.TextInput(label="Amount (THB)", placeholder="0.00")
        self.add_item(self.uid); self.add_item(self.amt)

    async def on_submit(self, itn: discord.Interaction):
        val = float(self.amt.value) if self.mode == "+" else -float(self.amt.value)
        async with aiosqlite.connect("shop.db") as db:
            await db.execute("INSERT INTO users (user_id, balance) VALUES (?,?) ON CONFLICT(user_id) DO UPDATE SET balance=balance+?", (int(self.uid.value), val, val))
            await db.commit()
        await itn.response.send_message(f"✅ ทำการ {'เพิ่ม' if self.mode == '+' else 'หัก'} เงินเรียบร้อย", ephemeral=True)

class AddKeyModal(ui.Modal):
    def __init__(self, pid, pname):
        super().__init__(title=f"🔑 Stock: {pname}")
        self.pid = pid
        self.keys = ui.TextInput(label="Keys (1 per line)", style=discord.TextStyle.paragraph)
        self.add_item(self.keys)

    async def on_submit(self, itn: discord.Interaction):
        k_list = self.keys.value.split('\n')
        async with aiosqlite.connect("shop.db") as db:
            for k in k_list:
                if k.strip(): await db.execute("INSERT INTO inventory (prod_id, key_text) VALUES (?,?)", (self.pid, k.strip()))
            await db.commit()
        await itn.response.send_message(f"✅ เติมสต็อก {len(k_list)} รายการสำเร็จ", ephemeral=True)

# --- [ UI: ADMIN DASHBOARD ] ---
class AdminDash(ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @ui.button(label="📦 เพิ่มสินค้า", style=discord.ButtonStyle.gray, row=0)
    async def add_p(self, itn, btn):
        class PModal(ui.Modal, title="Add Product"):
            n = ui.TextInput(label="Name"); p = ui.TextInput(label="Price")
            async def on_submit(self, i):
                async with aiosqlite.connect("shop.db") as db:
                    await db.execute("INSERT INTO products (name, price) VALUES (?,?)", (self.n.value, float(self.p.value)))
                    await db.commit()
                await i.response.send_message("✅ Success", ephemeral=True)
        await itn.response.send_modal(PModal())

    @ui.button(label="🔑 จัดการคีย์", style=discord.ButtonStyle.gray, row=0)
    async def stock(self, itn, btn):
        async with aiosqlite.connect("shop.db") as db:
            prods = await (await db.execute("SELECT id, name FROM products")).fetchall()
        
        if not prods: return await itn.response.send_message("ไม่มีสินค้า", ephemeral=True)
        opts = [discord.SelectOption(label=p[1], value=str(p[0])) for p in prods]
        
        class StockSelector(ui.View):
            @ui.select(placeholder="เลือกสินค้าที่ต้องการจัดการสต็อก...", options=opts)
            async def callback(self, i, sel):
                pid = int(sel.values[0])
                pname = next(p[1] for p in prods if p[0] == pid)
                class SubView(ui.View):
                    @ui.button(label="➕ เติมคีย์", style=discord.ButtonStyle.success)
                    async def add(self, i2, b2): await i2.response.send_modal(AddKeyModal(pid, pname))
                    @ui.button(label="🗑️ ล้างสต็อกคีย์", style=discord.ButtonStyle.danger)
                    async def clr(self, i2, b2):
                        async with aiosqlite.connect("shop.db") as db:
                            await db.execute("DELETE FROM inventory WHERE prod_id=?", (pid,))
                            await db.commit()
                        await i2.response.send_message(f"🗑️ ล้างสต็อก {pname} แล้ว", ephemeral=True)
                await i.response.send_message(f"จัดการสต็อก: **{pname}**", view=SubView(), ephemeral=True)
        await itn.response.send_message("Stock Management", view=StockSelector(), ephemeral=True)

    @ui.button(label="➕ เพิ่มเงิน", style=discord.ButtonStyle.green, row=1)
    async def add_m(self, itn, btn): await itn.response.send_modal(MoneyModal("+"))

    @ui.button(label="💸 หักเงิน", style=discord.ButtonStyle.danger, row=1)
    async def rem_m(self, itn, btn): await itn.response.send_modal(MoneyModal("-"))

    @ui.button(label="🏦 ตั้งค่าบัญชี", style=discord.ButtonStyle.primary, row=2)
    async def set_b(self, itn, btn):
        class BModal(ui.Modal, title="Bank Setup"):
            b = ui.TextInput(label="Bank"); n = ui.TextInput(label="Number"); a = ui.TextInput(label="Account Name")
            async def on_submit(self, i):
                txt = f"🏦 ธนาคาร: {self.b.value}\n🔢 เลขบัญชี: {self.n.value}\n👤 ชื่อบัญชี: {self.a.value}"
                async with aiosqlite.connect("shop.db") as db:
                    await db.execute("UPDATE settings SET value=? WHERE key='bank_info'", (txt,))
                    await db.commit()
                await i.response.send_message("✅ Updated", ephemeral=True)
        await itn.response.send_modal(BModal())

# --- [ UI: SHOP FRONTEND ] ---
class ShopView(ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @ui.button(label="🛒 Buy Products", style=discord.ButtonStyle.gray, custom_id="shop:buy")
    async def buy(self, itn, btn):
        async with aiosqlite.connect("shop.db") as db:
            prods = await (await db.execute("SELECT id, name, price FROM products")).fetchall()
        
        if not prods: return await itn.response.send_message("No items", ephemeral=True)
        
        opts = []
        for p in prods:
            async with aiosqlite.connect("shop.db") as db:
                count = await (await db.execute("SELECT COUNT(*) FROM inventory WHERE prod_id=?", (p[0],))).fetchone()
            opts.append(discord.SelectOption(label=f"{p[1]}", description=f"{p[2]}฿ | Stock: {count[0]}", value=str(p[0])))

        class Selector(ui.View):
            @ui.select(placeholder="-- เลือกสินค้าที่ต้องการ --", options=opts)
            async def callback(self, i, sel):
                pid = int(sel.values[0])
                async with aiosqlite.connect("shop.db") as db:
                    p = await (await db.execute("SELECT name, price FROM products WHERE id=?", (pid,))).fetchone()
                    s = await (await db.execute("SELECT id, key_text FROM inventory WHERE prod_id=? LIMIT 1", (pid,))).fetchone()
                    u = await (await db.execute("SELECT balance FROM users WHERE user_id=?", (i.user.id,))).fetchone()
                    bal = u[0] if u else 0

                if not s: return await i.response.send_message("❌ Out of Stock", ephemeral=True)
                if bal < p[1]: return await i.response.send_message(f"❌ เงินไม่พอ (มี {bal}฿)", ephemeral=True)

                async with aiosqlite.connect("shop.db") as db:
                    await db.execute("UPDATE users SET balance=balance-? WHERE user_id=?", (p[1], i.user.id))
                    await db.execute("DELETE FROM inventory WHERE id=?", (s[0],))
                    await db.commit()

                emb = discord.Embed(title="📦 Purchase Success", description=f"**Item:** {p[0]}\n**Key:** `{s[1]}`", color=0x2ecc71)
                try: await i.user.send(embed=emb); await i.response.send_message("✅ ของถูกส่งไปที่ DM แล้ว", ephemeral=True)
                except: await i.response.send_message(f"⚠️ DM ปิด! นี่คือคีย์ของคุณ: `{s[1]}`", ephemeral=True)
        await itn.response.send_message("เลือกสินค้า:", view=Selector(), ephemeral=True)

    @ui.button(label="💸 Topup", style=discord.ButtonStyle.gray, custom_id="shop:topup")
    async def topup(self, itn, btn):
        overwrites = {itn.guild.default_role: discord.PermissionOverwrite(read_messages=False), itn.user: discord.PermissionOverwrite(read_messages=True, send_messages=True)}
        ch = await itn.guild.create_text_channel(f"💳-{itn.user.name}", overwrites=overwrites)
        async with aiosqlite.connect("shop.db") as db:
            info = await (await db.execute("SELECT value FROM settings WHERE key='bank_info'")).fetchone()
        
        emb = discord.Embed(title="💳 TOPUP PAYMENT", description=f"```\n{info[0]}\n```\n*ส่งสลิปโอนเงินในห้องนี้*", color=0xFFFFFF)
        await ch.send(f"{itn.user.mention}", embed=emb, view=TicketView())
        await itn.response.send_message(f"✅ เปิดทิกเก็ตแล้ว: {ch.mention}", ephemeral=True)

# --- [ COMMANDS ] ---
@bot.command()
@commands.has_permissions(administrator=True)
async def setupshop(ctx):
    async with aiosqlite.connect("shop.db") as db:
        n = await (await db.execute("SELECT value FROM settings WHERE key='shop_name'")).fetchone()
        b = await (await db.execute("SELECT value FROM settings WHERE key='banner_url'")).fetchone()
    
    emb = discord.Embed(title=f"▬▬▬  {n[0]}  ▬▬▬", description="> *Premium Quality & Fast Delivery*\n> *เลือกสินค้าและเติมเงินผ่านระบบอัตโนมัติ*", color=0x2b2d31)
    emb.set_image(url=b[0])
    emb.set_footer(text="Verified System • 24/7 Online")
    await ctx.send(embed=emb, view=ShopView())

@bot.command()
@commands.has_permissions(administrator=True)
async def setupdashboard(ctx):
    emb = discord.Embed(title="⚙️ SINTEX ADMINISTRATIVE", description="*System Management Dashboard*", color=0x2b2d31)
    await ctx.send(embed=emb, view=AdminDash())

@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.MissingPermissions): await ctx.send("❌ Admin Only", delete_after=3)

bot.run(TOKEN)