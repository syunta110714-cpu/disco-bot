import os
import logging
from datetime import datetime, date
from datetime import timezone, timedelta

import discord
from discord import app_commands
from discord.ext import commands, tasks
from dotenv import load_dotenv

from database import Database

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")
REPORT_CHANNEL_ID = int(os.getenv("REPORT_CHANNEL_ID", "0"))
TZ = timezone(timedelta(hours=9))

logging.basicConfig(level=logging.INFO)
db = Database("tasks.db")

intents = discord.Intents.default()
intents.members = True
intents.message_content = True
class TaskBot(commands.Bot):
    async def setup_hook(self):
        await db.initialize()
        await self.tree.sync()
        report_loop.start()

bot = TaskBot(command_prefix="!", intents=intents)

def local_now():
    return datetime.now(TZ)

def status_label(status: str) -> str:
    return {"todo": "未着手", "doing": "進行中", "done": "完了"}.get(status, status)

def completed_today_jst(t) -> bool:
    # completed_at はUTCのISO文字列で保存されているので、日本時間に直して比較する
    if not t["completed_at"]:
        return False
    return datetime.fromisoformat(t["completed_at"]).astimezone(TZ).date() == local_now().date()

async def get_report_channel():
    channel = bot.get_channel(REPORT_CHANNEL_ID)
    if channel is None and REPORT_CHANNEL_ID:
        try:
            channel = await bot.fetch_channel(REPORT_CHANNEL_ID)
        except discord.HTTPException:
            return None
    return channel

async def make_report(guild: discord.Guild, morning: bool) -> str:
    tasks_list = await db.list_tasks(guild.id, include_done=not morning)
    active = [t for t in tasks_list if t["status"] != "done"]
    done = [t for t in tasks_list if t["status"] == "done"]
    members = [m for m in guild.members if not m.bot]
    assigned_ids = {t["assignee_id"] for t in active if t["assignee_id"] is not None}
    unassigned_people = [m for m in members if m.id not in assigned_ids]

    heading = "☀️ **朝のタスク報告（8:00）**" if morning else "🌙 **夜のタスク報告（21:00）**"
    lines = [heading, f"集計日時：{local_now():%Y/%m/%d %H:%M}", ""]

    def active_lines():
        out = []
        if active:
            for t in active[:25]:
                who = f"<@{t['assignee_id']}>" if t["assignee_id"] else "未割り当て"
                due = f"｜期限：{t['due_date']}" if t["due_date"] else ""
                out.append(f"• `#{t['id']}` {discord.utils.escape_markdown(t['title'])} — {who}（{status_label(t['status'])}）{due}")
        else:
            out.append("未完了タスクはありません。")
        return out

    if morning:
        lines.append("**📌 未完了タスク**")
        lines += active_lines()
    else:
        lines.append("**✅ 今日完了したタスク**")
        todays_done = [t for t in done if completed_today_jst(t)]
        if todays_done:
            for t in todays_done[:25]:
                who = f"<@{t['assignee_id']}>" if t["assignee_id"] else "担当者なし"
                lines.append(f"• `#{t['id']}` {discord.utils.escape_markdown(t['title'])} — {who}")
        else:
            lines.append("今日完了したタスクはありません。")
        lines += ["", "**🕒 未完了タスク**"]
        lines += active_lines()

    overdue = [t for t in active if t["due_date"] and t["due_date"] < local_now().date().isoformat()]
    lines += ["", f"**⚠️ 期限超過：{len(overdue)}件**"]
    for t in overdue[:10]:
        lines.append(f"• `#{t['id']}` {discord.utils.escape_markdown(t['title'])}（期限：{t['due_date']}）")

    lines += ["", f"**👤 タスク未割り当てメンバー：{len(unassigned_people)}人**"]
    if unassigned_people:
        names = [m.mention for m in unassigned_people[:40]]
        lines.append("、".join(names))
        if len(unassigned_people) > 40:
            lines.append(f"ほか {len(unassigned_people)-40} 人")
    else:
        lines.append("全員に未完了タスクが割り当てられています。")

    return "\n".join(lines)[:1950]

@tasks.loop(minutes=1)
async def report_loop():
    now = local_now()
    if (now.hour, now.minute) not in [(8, 0), (21, 0)]:
        return
    kind = "morning" if now.hour == 8 else "evening"
    key = f"{now.date().isoformat()}-{kind}"
    if await db.was_report_sent(key):
        return
    channel = await get_report_channel()
    if channel is None:
        logging.error("REPORT_CHANNEL_ID is missing or the bot cannot access the channel.")
        return
    for guild in bot.guilds:
        try:
            await guild.chunk()
            await channel.send(await make_report(guild, kind == "morning"))
        except (discord.HTTPException, discord.Forbidden) as exc:
            logging.exception("Could not send report: %s", exc)
    await db.mark_report_sent(key)

@report_loop.before_loop
async def before_report_loop():
    await bot.wait_until_ready()

@bot.event
async def on_ready():
    logging.info("Logged in as %s", bot.user)

@bot.tree.command(name="task_add", description="タスクを追加します")
@app_commands.describe(title="タスク名", assignee="担当者（省略可）", due_date="期限（YYYY-MM-DD、省略可）")
async def task_add(interaction: discord.Interaction, title: str, assignee: discord.Member | None = None, due_date: str | None = None):
    if due_date:
        try:
            date.fromisoformat(due_date)
        except ValueError:
            await interaction.response.send_message("期限は YYYY-MM-DD 形式で入力してください。", ephemeral=True)
            return
    task_id = await db.add_task(interaction.guild_id, title, assignee.id if assignee else None, due_date)
    await interaction.response.send_message(f"✅ タスクを登録しました：`#{task_id}` **{discord.utils.escape_markdown(title)}**")

@bot.tree.command(name="task_list", description="タスク一覧を表示します")
@app_commands.choices(status=[
    app_commands.Choice(name="すべて", value="all"),
    app_commands.Choice(name="未着手", value="todo"),
    app_commands.Choice(name="進行中", value="doing"),
    app_commands.Choice(name="完了", value="done"),
])
async def task_list(interaction: discord.Interaction, status: app_commands.Choice[str] | None = None):
    rows = await db.list_tasks(interaction.guild_id, include_done=True)
    if status and status.value != "all":
        rows = [r for r in rows if r["status"] == status.value]
    if not rows:
        await interaction.response.send_message("該当するタスクはありません。", ephemeral=True)
        return
    lines = ["**📋 タスク一覧**"]
    for t in rows[:35]:
        who = f"<@{t['assignee_id']}>" if t["assignee_id"] else "未割り当て"
        due = f"｜期限 {t['due_date']}" if t["due_date"] else ""
        lines.append(f"`#{t['id']}` **{discord.utils.escape_markdown(t['title'])}** — {status_label(t['status'])}｜{who}{due}")
    if len(rows) > 35:
        lines.append(f"ほか {len(rows)-35} 件")
    await interaction.response.send_message("\n".join(lines), ephemeral=True)

@bot.tree.command(name="task_done", description="タスクを完了にします")
async def task_done(interaction: discord.Interaction, task_id: int):
    ok = await db.set_status(interaction.guild_id, task_id, "done")
    await interaction.response.send_message("✅ 完了にしました。" if ok else "そのタスクが見つかりません。", ephemeral=True)

@bot.tree.command(name="task_start", description="タスクを進行中にします")
async def task_start(interaction: discord.Interaction, task_id: int):
    ok = await db.set_status(interaction.guild_id, task_id, "doing")
    await interaction.response.send_message("🔄 進行中にしました。" if ok else "そのタスクが見つかりません。", ephemeral=True)

@bot.tree.command(name="task_assign", description="タスクの担当者を設定します")
async def task_assign(interaction: discord.Interaction, task_id: int, member: discord.Member):
    ok = await db.assign(interaction.guild_id, task_id, member.id)
    await interaction.response.send_message(f"担当者を {member.mention} に設定しました。" if ok else "そのタスクが見つかりません。", ephemeral=True)

@bot.tree.command(name="task_delete", description="タスクを削除します")
async def task_delete(interaction: discord.Interaction, task_id: int):
    ok = await db.delete_task(interaction.guild_id, task_id)
    await interaction.response.send_message("🗑️ タスクを削除しました。" if ok else "そのタスクが見つかりません。", ephemeral=True)

@bot.tree.command(name="task_edit", description="タスク名を変更します")
async def task_edit(interaction: discord.Interaction, task_id: int, title: str):
    ok = await db.edit_title(interaction.guild_id, task_id, title)
    await interaction.response.send_message("✏️ タスク名を変更しました。" if ok else "そのタスクが見つかりません。", ephemeral=True)

if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN が .env に設定されていません。")

bot.run(TOKEN)
