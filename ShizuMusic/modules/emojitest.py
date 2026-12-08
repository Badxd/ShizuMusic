# ═══════════════════════════════════════════════════════════════
#  Temporary diagnostic command — /emojitest
#  Sends the same custom-emoji IDs two different ways so you can
#  see exactly which delivery path is losing the premium emoji.
#  Delete this file once you're done debugging.
# ═══════════════════════════════════════════════════════════════

from pyrogram import filters
from pyrogram.types import Message

import config
from ShizuMusic import bot
from ShizuMusic.modules.block import user_allowed
from ShizuMusic.utils.language import chat_strings
from nextgram import rich_heading, rich_send


# ── /getemojiid ──────────────────────────────────────────────────────────────
# Reply to ANY message containing the custom/premium emoji you actually want,
# and this tells you its real id — so you can stop guessing/copying ids from
# random lists and just grab the correct one yourself.
@bot.on_message(filters.command("getemojiid") & user_allowed)
async def getemojiid_cmd(client, message: Message) -> None:
    target = message.reply_to_message
    if not target:
        await rich_send(
            bot, message.chat.id,
            "Reply to a message that CONTAINS the custom/premium emoji you "
            "want the id of, then send /getemojiid again.",
        )
        return

    found = []
    for entity in (target.entities or []) + (target.caption_entities or []):
        if entity.type.name == "CUSTOM_EMOJI" if hasattr(entity.type, "name") else str(entity.type) == "custom_emoji":
            text_src = target.text or target.caption or ""
            emoji_char = text_src[entity.offset: entity.offset + entity.length]
            found.append((entity.custom_emoji_id, emoji_char))

    if not found:
        await rich_send(
            bot, message.chat.id,
            "No custom/premium emoji found in that message (it might be a "
            "plain unicode emoji, which has no id to grab).",
        )
        return

    lines = [f'<emoji id="{eid}">{ch}</emoji> → id = <code>{eid}</code>' for eid, ch in found]
    await rich_send(bot, message.chat.id, "<b>Found:</b>\n" + "\n".join(lines))

# A couple of your own IDs (from en.yml) + one widely-used "known good"
# ID that is referenced directly in Telegram's own Bot API examples.
_TEST_IDS = [
    ("5368324170671202286", "👍", "known-good (Telegram's own example ID)"),
    ("6007938409857815902", "🎧", "your now_playing_title id"),
    ("5931621672846103580", "💫", "your loading_title id"),
    ("5222148368955877900", "🔥", "your E_RESUME / onboarding_why id"),
]


@bot.on_message(filters.command("emojitest") & user_allowed)
async def emojitest_cmd(client, message: Message) -> None:
    chat_id = message.chat.id

    # 1) PLAIN path — no <h*> / rich-only tags, so rich_send()
    #    never calls send_rich_message(), it goes straight to the
    #    normal client.send_message(parse_mode=HTML) path.
    plain_lines = [
        f'<emoji id="{eid}">{fallback}</emoji> — {label}'
        for eid, fallback, label in _TEST_IDS
    ]
    await rich_send(
        bot, chat_id,
        "<b>PLAIN HTML test (no rich_heading):</b>\n" + "\n".join(plain_lines),
    )

    # 2) RICH path — wrapped in rich_heading(), which produces <h3>,
    #    forcing rich_send() through send_rich_message() first
    #    (the exact path now_playing_title / loading_title use).
    rich_lines = [
        f'<emoji id="{eid}">{fallback}</emoji> — {label}'
        for eid, fallback, label in _TEST_IDS
    ]
    await rich_send(
        bot, chat_id,
        rich_heading("RICH (h3) test — same IDs:", level=3)
        + "\n".join(rich_lines),
    )

    # 3) REAL path — pulled straight from the loaded lang dict, exactly
    #    like now_playing_title / loading_title do in core/player.py.
    #    If PREMIUM_EMOJI is False on this deployment, _strip_premium_emoji()
    #    already stripped the <emoji> tags out of this dict at startup —
    #    this block will show PLAIN emoji even though blocks 1 and 2 above
    #    show real glossy ones.
    lang = chat_strings(chat_id)
    await rich_send(
        bot, chat_id,
        f"<b>REAL lang-dict test (config.PREMIUM_EMOJI = {config.PREMIUM_EMOJI}):</b>",
    )
    # exactly how core/player.py builds now_playing_title
    await rich_send(bot, chat_id, rich_heading(lang["now_playing_title"], level=3))
    # exactly how core/player.py builds loading_title
    await rich_send(bot, chat_id, rich_heading(lang["loading_title"], level=3))

    # raw repr, so we can see the EXACT string bytes in memory right now —
    # catches duplicate-key / wrong-language / stale-cache issues at a glance.
    import html as _html
    await rich_send(
        bot, chat_id,
        "<b>raw repr (what's actually loaded right now):</b>\n"
        f"<code>now_playing_title = {_html.escape(repr(lang['now_playing_title']))}</code>\n\n"
        f"<code>loading_title = {_html.escape(repr(lang['loading_title']))}</code>",
    )

    await rich_send(
        bot, chat_id,
        "If block 1 shows real glossy emoji but block 2 doesn't → "
        "the bug is in the rich-message (send_rich_message) path, "
        "not your emoji IDs.\n\n"
        "If NEITHER block shows glossy emoji (just plain 👍🎧💫🔥) → "
        "the IDs themselves (or PREMIUM_EMOJI / group sticker "
        "permission) are the problem, not rich_heading.\n\n"
        "If block 3 (REAL lang-dict) shows PLAIN emoji while blocks 1/2 "
        "show glossy ones → config.PREMIUM_EMOJI is False on this "
        "deployment's env vars — that's the fix needed.",
    )
