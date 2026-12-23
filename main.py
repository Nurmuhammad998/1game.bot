import asyncio
import html
import logging
import os
import urllib.parse
import uuid

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InlineQuery,
    InlineQueryResultArticle,
    InputTextMessageContent,
    Message,
)
from ddgs import DDGS
from dotenv import load_dotenv

load_dotenv()

BOT_NAME = "Gambot"
router = Router()

QUERY_CACHE: dict[str, str] = {}
MAX_CACHE_SIZE = 500
MAX_CALLBACK_DATA_LEN = 64

BLOCKED_DOMAINS: tuple[str, ...] = (
    "youtube.com",
    "youtu.be",
    "m.youtube.com",
    "instagram.com",
    "tiktok.com",
    "facebook.com",
    "fb.watch",
    "pinterest.com",
    "reddit.com",
    "x.com",
    "twitter.com",
)

SHORT_ALIASES: dict[str, str] = {
    "pubg": "PUBG Mobile",
    "clash": "Clash of Clans",
    "coc": "Clash of Clans",
    "cr": "Clash Royale",
    "brawl": "Brawl Stars",
    "mc": "Minecraft",
    "mineckraft": "Minecraft",
    "gta": "Grand Theft Auto",
    "gta5": "Grand Theft Auto V",
    "gta 5": "Grand Theft Auto V",
    "cod": "Call of Duty Mobile",
    "ml": "Mobile Legends",
    "ff": "Free Fire",
    "cs": "Counter-Strike 2",
    "cs2": "Counter-Strike 2",
    "val": "Valorant",
    "dota": "Dota 2",
    "lol": "League of Legends",
    "ef": "eFootball",
    "pes": "eFootball",
}

PLATFORMS: dict[str, tuple[str, str, str]] = {
    "pc": ("PC (Steam)", "🖥", "site:store.steampowered.com"),
    "android": ("Android", "🤖", "site:play.google.com/store/apps"),
    "ios": ("iOS (App Store)", "🍎", "site:apps.apple.com"),
    "online": ("Onlayn o'ynash", "🕹", "play online browser OR cloud gaming"),
}

GAME_GUIDES: dict[str, dict[str, str]] = {
    "minecraft": {
        "category": "Sandbox / Qurilish",
        "title": "Minecraft",
        "info": (
            "Dunyodagi eng mashhur qurilish va omon qolish o'yini. "
            "PC da launcher orqali, telefonda rasmiy do'kon orqali yoki brauzer/serverlarda o'ynaladi."
        ),
        "download": (
            "PC: https://tlauncher.org/ (bepul launcher) yoki https://www.minecraft.net/ | "
            "Mobil: Google Play / App Store"
        ),
        "online": (
            "Brauzer / Onlayn: https://classic.minecraft.net/ yoki onlayn sandbox/server kataloglari "
            "(Poki / CrazyGames o'xshash o'yinlar). To'liq versiya uchun bulutli xizmatlar yoki serverga ulanish kerak."
        ),
        "how_to_play": (
            "1. Onlayn yoki launcher versiyani tanlang.\n"
            "2. Nikneym kiriting va versiyani (masalan, 1.20.4) tanlang.\n"
            "3. O'yinga kiring va dunyo yarating."
        ),
    },
    "counter-strike 2": {
        "category": "FPS / Taktik otishma",
        "title": "Counter-Strike 2",
        "info": "5v5 jamoaviy otishma o'yini. Steam platformasida bepul.",
        "download": "https://store.steampowered.com/app/730/CounterStrike_2/",
        "online": (
            "To'g'ridan-to'g'ri brauzerda rasmiy CS2 ishlamaydi; bulutli o'yin (GeForce NOW) "
            "yoki brauzerdagi FPS muqobillar (CrazyGames / Poki) orqali o'ynash mumkin."
        ),
        "how_to_play": (
            "1. Steam yoki bulutli xizmatga kiring.\n"
            "2. Counter-Strike 2 ni tanlang.\n"
            "3. Play tugmasi bilan o'yinga kiring."
        ),
    },
    "pubg mobile": {
        "category": "Battle Royale",
        "title": "PUBG Mobile",
        "info": "100 o'yinchi bir xaritada omon qolish uchun kurashadigan mobil o'yin.",
        "download": "Android: Google Play | iOS: App Store | PC: https://www.gameloop.com/",
        "online": (
            "To'g'ridan-to'g'ri brauzerda to'liq versiyasi yo'q; brauzerda Battle Royale muqobillarini "
            "(CrazyGames / Poki) sinab ko'rishingiz mumkin."
        ),
        "how_to_play": (
            "1. Ilovani o'rnating yoki onlayn Battle Royale muqobilini oching.\n"
            "2. Akkauntga kiring.\n"
            "3. Xarita tanlab, Start bosing."
        ),
    },
    "grand theft auto v": {
        "category": "Open World / Action",
        "title": "Grand Theft Auto V",
        "info": "Ochiq dunyodagi mashhur sarguzasht va GTA Online rejimi bor o'yin.",
        "download": "https://store.steampowered.com/app/271590/Grand_Theft_Auto_V/ yoki Epic Games Store",
        "online": (
            "GTA Online — o'yin ichidagi ko'p o'yinchi rejimi. Brauzerda o'ynash uchun "
            "cloud gaming xizmatlari yoki brauzerdagi ochiq dunyo/haydash o'yinlari ishlatiladi."
        ),
        "how_to_play": (
            "1. O'yinni oching yoki bulutli sessiyani boshlang.\n"
            "2. Rockstar Games akkauntga kiring.\n"
            "3. Story Mode yoki GTA Online ni tanlang."
        ),
    },
    "valorant": {
        "category": "Tactical Shooter",
        "title": "Valorant",
        "info": "Riot Games ning qobiliyatli jamoaviy otishma o'yini.",
        "download": "https://playvalorant.com/",
        "online": (
            "Onlayn tarmoq o'yini (Riot serverlari). Brauzerda to'g'ridan-to'g'ri o'ynalmaydi, "
            "lekin brauzerda taktik shooter muqobillarini ko'rish mumkin."
        ),
        "how_to_play": (
            "1. Riot Client orqali kiring.\n"
            "2. Agent tanlang.\n"
            "3. Match boshlab jamoa bilan o'ynang."
        ),
    },
    "dota 2": {
        "category": "MOBA",
        "title": "Dota 2",
        "info": "5v5 strategik jamoaviy arena o'yini.",
        "download": "https://store.steampowered.com/app/570/Dota_2/",
        "online": (
            "Onlayn jamoaviy o'yin. Brauzerda to'g'ridan-to'g'ri ishlamaydi; "
            "bulutli o'yin yoki brauzer MOBA/arena o'yinlarini sinash mumkin."
        ),
        "how_to_play": (
            "1. Steam orqali kiring.\n"
            "2. Qahramon tanlang.\n"
            "3. Find Match bilan o'yinga kiring."
        ),
    },
    "league of legends": {
        "category": "MOBA",
        "title": "League of Legends",
        "info": "Riot Games ning mashhur 5v5 MOBA o'yini.",
        "download": "https://www.leagueoflegends.com/",
        "online": (
            "Onlayn 5v5 o'yin. Brauzerda to'g'ridan-to'g'ri ishlamaydi; "
            "brauzer MOBA muqobillarini ko'rishingiz mumkin."
        ),
        "how_to_play": (
            "1. Riot Client orqali kiring.\n"
            "2. Play -> Summoner's Rift ni tanlang.\n"
            "3. Qahramon va linani tanlang."
        ),
    },
    "roblox": {
        "category": "Sandbox / Platforma",
        "title": "Roblox",
        "info": "Millionlab foydalanuvchi o'yinlari jamlangan bepul platforma.",
        "download": "https://www.roblox.com/download",
        "online": (
            "Saytning o'zida (https://www.roblox.com/) akkauntga kirib, ko'plab o'yinlarni "
            "tezkor ishga tushirish mumkin (ba'zilari Roblox Player talab qiladi)."
        ),
        "how_to_play": (
            "1. Akkaunt yarating.\n"
            "2. Xohlagan o'yinni tanlang.\n"
            "3. Play bosib o'yinga kiring."
        ),
    },
    "brawl stars": {
        "category": "Mobil Action / 3v3",
        "title": "Brawl Stars",
        "info": "Supercell ning tezkor jangovar mobil o'yini.",
        "download": "Google Play / App Store yoki TapTap (hudud cheklovi bo'lsa)",
        "online": (
            "Asosan mobil ilova; brauzerda 3v3 arena / brawl uslubidagi o'yinlarni "
            "Poki yoki CrazyGames da topish mumkin."
        ),
        "how_to_play": (
            "1. O'yinni oching.\n"
            "2. Brawler tanlang.\n"
            "3. Rejim tanlab jangga kiring."
        ),
    },
    "clash of clans": {
        "category": "Strategiya",
        "title": "Clash of Clans",
        "info": "Baza qurish va klan urushlariga asoslangan strategik o'yin.",
        "download": "Google Play / App Store yoki TapTap",
        "online": (
            "Asosan mobil strategiya; brauzerda baza qurish / strategiya o'yinlarini "
            "CrazyGames / Poki da ko'rish mumkin."
        ),
        "how_to_play": (
            "1. Qishloqni oching.\n"
            "2. Resurs va binolarni rivojlantiring.\n"
            "3. Qo'shin yig'ib hujumga o'ting."
        ),
    },
    "clash royale": {
        "category": "Kartali Strategiya",
        "title": "Clash Royale",
        "info": "1v1 va 2v2 kartali duel strategiyasi.",
        "download": "Google Play / App Store yoki TapTap",
        "online": (
            "Asosan mobil duel o'yini; brauzerda kartali yoki tower defense/duel o'yinlarini "
            "sinab ko'rishingiz mumkin."
        ),
        "how_to_play": (
            "1. 8 ta kartadan deck tuzing.\n"
            "2. Battle tugmasini bosing.\n"
            "3. Raqib minoralarini yo'q qiling."
        ),
    },
    "mobile legends": {
        "category": "Mobil MOBA",
        "title": "Mobile Legends: Bang Bang",
        "info": "Telefon uchun tezkor 5v5 MOBA o'yini.",
        "download": "Google Play / App Store",
        "online": (
            "Mobil 5v5 o'yin; brauzerda MOBA/arena muqobillarini qidirish mumkin."
        ),
        "how_to_play": (
            "1. Ilovani oching.\n"
            "2. Qahramon tanlang.\n"
            "3. Classic yoki Ranked rejimini boshlang."
        ),
    },
    "free fire": {
        "category": "Mobil Battle Royale",
        "title": "Free Fire",
        "info": "Kuchsiz telefonlarda ham yaxshi ishlaydigan Battle Royale o'yini.",
        "download": "Google Play / App Store",
        "online": (
            "Mobil Battle Royale; brauzerda tezkor otishma/BR o'yinlarini sinash mumkin."
        ),
        "how_to_play": (
            "1. Ilovani oching.\n"
            "2. Akkauntga kiring.\n"
            "3. Match boshlang."
        ),
    },
    "call of duty mobile": {
        "category": "Mobil FPS / BR",
        "title": "Call of Duty: Mobile",
        "info": "Multiplayer va Battle Royale rejimlari bor mobil otishma o'yini.",
        "download": "Google Play / App Store",
        "online": (
            "Mobil FPS/BR; brauzerda FPS o'yinlarini Poki / CrazyGames da o'ynash mumkin."
        ),
        "how_to_play": (
            "1. Ilovani oching.\n"
            "2. MP yoki BR rejimini tanlang.\n"
            "3. O'yinga kiring."
        ),
    },
    "efootball": {
        "category": "Futbol Simulyatori",
        "title": "eFootball",
        "info": "Konami ning bepul futbol o'yini (PC, konsol va mobil).",
        "download": "Steam / Google Play / App Store",
        "online": (
            "Onlayn PvP va tadbirlar bor; brauzerda futbol/arkada o'yinlarini sinash mumkin."
        ),
        "how_to_play": (
            "1. Jamoa va murabbiy tanlang.\n"
            "2. Match -> Events yoki PvP ga kiring.\n"
            "3. O'yinni boshlang."
        ),
    },
    "ea sports fc": {
        "category": "Futbol Simulyatori",
        "title": "EA Sports FC",
        "info": "Litsenziyalangan klublar va ligalar bilan futbol simulyatori.",
        "download": "EA App / Steam / PlayStation / Xbox / Mobil",
        "online": (
            "Onlayn rejimlar bor; brauzerda xCloud yoki futbol mini-o'yinlarini ko'rish mumkin."
        ),
        "how_to_play": (
            "1. Rejimni tanlang.\n"
            "2. Tarkibni sozlang.\n"
            "3. Match boshlang."
        ),
    },
    "genshin impact": {
        "category": "Action RPG / Gacha",
        "title": "Genshin Impact",
        "info": "Ochiq dunyoli anime uslubidagi RPG o'yin.",
        "download": "https://genshin.hoyoverse.com/ yoki mobil do'konlar",
        "online": (
            "Brauzerda bulutli versiyasi (Genshin Impact Cloud) mavjud bo'lgan hududlarda "
            "brauzer orqali ham o'ynash mumkin."
        ),
        "how_to_play": (
            "1. Server tanlang.\n"
            "2. Qahramonlar guruhini tuzing.\n"
            "3. Teyvat dunyosini o'rganing."
        ),
    },
    "honkai star rail": {
        "category": "Turn-based RPG",
        "title": "Honkai: Star Rail",
        "info": "Kosmik sarguzashtli navbatma-navbat RPG.",
        "download": "https://hsr.hoyoverse.com/ yoki mobil do'konlar",
        "online": (
            "Asosan ilova/kompyuter o'yini; brauzerda RPG muqobillarini ko'rish mumkin."
        ),
        "how_to_play": (
            "1. Serverni tanlang.\n"
            "2. Jamoa tuzing.\n"
            "3. Missiyalarni boshlang."
        ),
    },
    "fortnite": {
        "category": "Battle Royale / Creative",
        "title": "Fortnite",
        "info": "Epic Games ning qurilish va nol-qurilish rejimlari bor o'yini.",
        "download": "Epic Games Launcher / Konsol / Mobil (hududga qarab)",
        "online": (
            "Xbox Cloud Gaming (xCloud) va Amazon Luna / GeForce NOW kabi xizmatlarda "
            "brauzer orqali o'ynash mumkin (hududga qarab)."
        ),
        "how_to_play": (
            "1. Bulutli xizmat yoki launcher orqali kiring.\n"
            "2. Zero Build yoki Battle Royale ni tanlang.\n"
            "3. O'yinga kiring."
        ),
    },
    "apex legends": {
        "category": "Hero Battle Royale",
        "title": "Apex Legends",
        "info": "3 kishilik jamoaviy tezkor Battle Royale.",
        "download": "Steam / EA App / Konsol",
        "online": (
            "Onlayn jamoaviy o'yin; brauzerda shooter muqobillarini ko'rish mumkin."
        ),
        "how_to_play": (
            "1. Legend tanlang.\n"
            "2. Trio yoki Ranked ga kiring.\n"
            "3. Jamoa bilan g'alaba qozoning."
        ),
    },
    "cyberpunk 2077": {
        "category": "Action RPG",
        "title": "Cyberpunk 2077",
        "info": "Kelajak shahridagi hikoyali ochiq dunyo RPG o'yini.",
        "download": "Steam / GOG / Epic Games / Konsol",
        "online": (
            "GeForce NOW kabi bulutli o'yin xizmatlari orqali kuchli kompyutersiz ham "
            "yuqori grafikada o'ynash mumkin."
        ),
        "how_to_play": (
            "1. Bulutli sessiya yoki o'yinni oching.\n"
            "2. Qahramon yarating.\n"
            "3. Night City missiyalarini boshlang."
        ),
    },
    "the witcher 3": {
        "category": "Open World RPG",
        "title": "The Witcher 3: Wild Hunt",
        "info": "Mukofotlarga sazovor bo'lgan fantaziya RPG o'yini.",
        "download": "Steam / GOG / Epic Games / Konsol",
        "online": (
            "Bulutli o'yin xizmatlari (masalan, GeForce NOW) orqali onlayn oqimda o'ynash mumkin."
        ),
        "how_to_play": (
            "1. Qiyinlik darajasini tanlang.\n"
            "2. Kampaniyani boshlang.\n"
            "3. Topshiriqlarni bajaring."
        ),
    },
    "elden ring": {
        "category": "Soulslike / Action RPG",
        "title": "Elden Ring",
        "info": "Murakkab, lekin juda boy ochiq dunyo RPG o'yini.",
        "download": "Steam / PlayStation / Xbox",
        "online": (
            "Onlayn co-op/PvP elementlari bor; brauzerda soulslike/action muqobillarini ko'rish mumkin."
        ),
        "how_to_play": (
            "1. Class tanlang.\n"
            "2. Lands Between ni o'rganishni boshlang.\n"
            "3. Bosslarga tayyorlaning."
        ),
    },
    "red dead redemption 2": {
        "category": "Action / Adventure",
        "title": "Red Dead Redemption 2",
        "info": "Yovvoyi G'arb haqidagi chuqur hikoyali o'yin.",
        "download": "Steam / Rockstar Games Launcher / Konsol",
        "online": (
            "Red Dead Online rejimi bor; to'g'ridan-to'g'ri brauzer o'yini emas."
        ),
        "how_to_play": (
            "1. Story yoki Red Dead Online ni tanlang.\n"
            "2. Missiyalarni bajaring.\n"
            "3. Dunyoni o'rganing."
        ),
    },
    "among us": {
        "category": "Social Deduction",
        "title": "Among Us",
        "info": "Do'stlar bilan o'ynaladigan sotqinni topish o'yini.",
        "download": "Steam / Epic / Google Play / App Store",
        "online": (
            "Brauzerda itch.io yoki o'xshash ijtimoiy o'yinlarda do'stlar bilan o'ynash mumkin."
        ),
        "how_to_play": (
            "1. Lobbi kodini kiriting yoki yangi lobbi yarating.\n"
            "2. Vazifalarni bajaring.\n"
            "3. Muhokamada ovoz bering."
        ),
    },
    "rocket league": {
        "category": "Sport / Arcade",
        "title": "Rocket League",
        "info": "Mashinalar bilan futbol o'ynaladigan arkada o'yini.",
        "download": "Epic Games Launcher / Konsol",
        "online": (
            "Onlayn matchlar bor; brauzerda mashina futboli / arkada muqobillarini sinash mumkin."
        ),
        "how_to_play": (
            "1. Casual yoki Competitive tanlang.\n"
            "2. Maydonga kiring.\n"
            "3. Gol urib g'alaba qozoning."
        ),
    },
    "terraria": {
        "category": "2D Sandbox",
        "title": "Terraria",
        "info": "2D kashfiyot, bosslar va qurilishga boy o'yin.",
        "download": "Steam / GOG / Google Play / App Store",
        "online": (
            "Multiplayer serverlar bor; brauzerda 2D sandbox/qurilish o'yinlarini sinash mumkin."
        ),
        "how_to_play": (
            "1. Character va World yarating.\n"
            "2. Resurs yig'ing.\n"
            "3. Bosslarga qarshi kurashing."
        ),
    },
    "stardew valley": {
        "category": "Fermerlik / Simulyator",
        "title": "Stardew Valley",
        "info": "Xotirjam fermerlik, baliqchilik va shahar hayoti simulyatori.",
        "download": "Steam / GOG / Mobil do'konlar",
        "online": (
            "Co-op rejimi bor; brauzerda fermerlik/simulyator o'yinlarini Poki / CrazyGames da topish mumkin."
        ),
        "how_to_play": (
            "1. Ferma nomini kiriting.\n"
            "2. Ekin eking va fermaningizni rivojlantiring.\n"
            "3. Shahar aholisi bilan muloqot qiling."
        ),
    },
    "warzone": {
        "category": "Battle Royale / FPS",
        "title": "Call of Duty: Warzone",
        "info": "Katta xaritali bepul Battle Royale otishma o'yini.",
        "download": "Battle.net / Steam / Konsol",
        "online": (
            "Onlayn Battle Royale; brauzerda FPS/BR o'yinlarini ko'rish mumkin."
        ),
        "how_to_play": (
            "1. Battle Royale yoki Resurgence tanlang.\n"
            "2. Jamoa bilan tushing.\n"
            "3. Oxirgi tirik qolgan jamoa bo'ling."
        ),
    },
    "standoff 2": {
        "category": "Mobil FPS",
        "title": "Standoff 2",
        "info": "Mobil qurilmalar uchun taktik 5v5 otishma o'yini.",
        "download": "Google Play / App Store",
        "online": (
            "Mobil 5v5 o'yin; brauzerda FPS o'yinlarini Poki / CrazyGames da sinash mumkin."
        ),
        "how_to_play": (
            "1. Akkauntga kiring.\n"
            "2. Defuse yoki Team Deathmatch tanlang.\n"
            "3. Raundlarda g'alaba qozoning."
        ),
    },
}

GUIDE_TEXT = (
    f"⚡️ <b>{BOT_NAME}</b> — <i>Zamonaviy o'yin qidiruv va onlayn o'yin yordamchisi</i>\n\n"
    "<blockquote>"
    "<b>1. Bot ichida qidirish:</b>\n"
    "Istalgan o'yin nomini yozing — yuklab olish, <b>onlayn o'ynash</b> manbalari va qo'llanma chiqadi.\n\n"
    "<b>2. Istalgan chatda (Inline):</b>\n"
    "<code>@gambot o'yin_nomi</code> deb yozing va natijani chatga yuboring."
    "</blockquote>"
)


async def safe_edit_text(
    message: Message,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> None:
    """Xabar o'zgarmagan bo'lsa 'message is not modified' xatosini yutadi."""
    try:
        await message.edit_text(
            text,
            disable_web_page_preview=True,
            reply_markup=reply_markup,
        )
    except TelegramBadRequest as exc:
        if "message is not modified" not in str(exc).lower():
            raise


def _is_blocked_url(url: str) -> bool:
    try:
        parsed = urllib.parse.urlparse(url)
        host = parsed.netloc.lower()
        scheme = parsed.scheme.lower()
    except Exception:
        return True
    if scheme not in ("http", "https") or not host:
        return True
    return any(domain in host for domain in BLOCKED_DOMAINS)


def expand_short_query(game_name: str) -> str:
    normalized = " ".join(game_name.lower().strip().split())
    return SHORT_ALIASES.get(normalized, game_name.strip())


def find_game_guide(game_name: str) -> dict[str, str] | None:
    text = " ".join(game_name.lower().strip().split())
    expanded = " ".join(expand_short_query(text).lower().split())

    for key, guide in GAME_GUIDES.items():
        if key == text or key == expanded:
            return guide
    for key, guide in GAME_GUIDES.items():
        if key in text or key in expanded or guide["title"].lower() in text:
            return guide
    return None


def format_game_guide(guide: dict[str, str]) -> str:
    online_text = guide.get(
        "online",
        "Brauzer yoki bulutli xizmatlar (Poki, CrazyGames, itch.io, GeForce NOW) orqali tekshiring.",
    )
    return (
        f"⚡️ <b>{BOT_NAME}</b> · 📚 <b>{html.escape(guide['category'])}</b>\n"
        f"🎮 <b>{html.escape(guide['title'])}</b>\n\n"
        f"ℹ️ <b>Ma'lumot:</b>\n"
        f"<blockquote>{html.escape(guide['info'])}</blockquote>\n\n"
        f"🕹 <b>Onlayn o'ynash:</b>\n"
        f"<blockquote>{html.escape(online_text)}</blockquote>\n\n"
        f"📥 <b>Tortib olish:</b>\n"
        f"{html.escape(guide['download'])}\n\n"
        f"🚀 <b>O'yinga kirish:</b>\n"
        f"<blockquote>{html.escape(guide['how_to_play'])}</blockquote>"
    )


def build_download_guide(game_name: str, platform: str = "all") -> str:
    """API kalitsiz: to'g'ridan-to'g'ri onlayn o'ynash va qidiruv havolalari."""
    q = urllib.parse.quote_plus(f"{game_name} play online browser game")
    raw_q = urllib.parse.quote_plus(game_name)

    links = [
        f'• <a href="https://poki.com/en/search?q={raw_q}">Poki (Brauzer o\'yinlari)</a>',
        f'• <a href="https://www.crazygames.com/search?q={raw_q}">CrazyGames (Onlayn)</a>',
        f'• <a href="https://itch.io/games/html5/tag-browser/free?q={raw_q}">itch.io (Brauzerda bepul)</a>',
        '• <a href="https://gemini.google.com">Gemini’dan so‘rash (AI)</a>',
        f'• <a href="https://www.google.com/search?q={q}">Google qidiruv</a>',
    ]

    return (
        f"<b>💡 {html.escape(game_name)} uchun onlayn va tezkor havolalar:</b>\n"
        + "\n".join(links)
    )


def register_query_token(game_name: str, prefix_len: int = 14) -> str:
    """Callback data 64 baytdan oshmasligi uchun xavfsiz payload qaytaradi."""
    quoted = urllib.parse.quote(game_name, safe="")
    max_q_len = MAX_CALLBACK_DATA_LEN - prefix_len - 2
    if len(quoted) <= max_q_len:
        return f"q:{quoted}"

    token = uuid.uuid4().hex[:10]
    if len(QUERY_CACHE) >= MAX_CACHE_SIZE:
        oldest_key = next(iter(QUERY_CACHE))
        QUERY_CACHE.pop(oldest_key, None)
    QUERY_CACHE[token] = game_name
    return f"k:{token}"


def resolve_query_token(raw_payload: str) -> str:
    if raw_payload.startswith("k:"):
        return QUERY_CACHE.get(raw_payload[2:], "")
    if raw_payload.startswith("q:"):
        return urllib.parse.unquote(raw_payload[2:])
    return urllib.parse.unquote(raw_payload)


def build_direct_links(game_name: str, platform: str = "all") -> list[dict[str, str]]:
    """DDGS ishlamasa yoki natija bo'lmasa ham har doim ishlaydigan havolalar."""
    q = urllib.parse.quote_plus(game_name)
    all_links: dict[str, list[dict[str, str]]] = {
        "online": [
            {
                "title": f"{game_name} — Poki (Brauzerda o'ynash)",
                "href": f"https://poki.com/en/search?q={q}",
            },
            {
                "title": f"{game_name} — CrazyGames (Onlayn)",
                "href": f"https://www.crazygames.com/search?q={q}",
            },
            {
                "title": f"{game_name} — itch.io (Brauzer HTML5)",
                "href": f"https://itch.io/games/html5/tag-browser/free?q={q}",
            },
            {
                "title": f"{game_name} — Google'da onlayn qidirish",
                "href": f"https://www.google.com/search?q={q}+play+online+browser+game",
            },
        ],
        "pc": [
            {
                "title": f"{game_name} — Steam do'konida qidirish",
                "href": f"https://store.steampowered.com/search/?term={q}",
            },
            {
                "title": f"{game_name} — Epic Games Store",
                "href": f"https://store.epicgames.com/en-US/browse?q={q}",
            },
            {
                "title": f"{game_name} — itch.io (indie o'yinlar)",
                "href": f"https://itch.io/search?q={q}",
            },
        ],
        "android": [
            {
                "title": f"{game_name} — Google Play Store",
                "href": f"https://play.google.com/store/search?q={q}&c=apps",
            },
            {
                "title": f"{game_name} — TapTap (Android)",
                "href": f"https://www.taptap.io/search/{urllib.parse.quote(game_name)}",
            },
        ],
        "ios": [
            {
                "title": f"{game_name} — App Store (iOS)",
                "href": f"https://apps.apple.com/us/search?term={q}",
            },
        ],
    }

    if platform in all_links:
        links = list(all_links[platform])
    else:
        links = [
            all_links["online"][0],
            all_links["online"][1],
            all_links["pc"][0],
            all_links["android"][0],
            all_links["ios"][0],
        ]

    links.append(
        {
            "title": "Gemini’dan so‘rash (AI)",
            "href": "https://gemini.google.com",
        }
    )
    return links


def build_platform_keyboard(
    payload: str, active_platform: str | None = None
) -> InlineKeyboardMarkup:
    def btn_label(key: str, icon: str, text: str) -> str:
        return f"✦ {icon} {text}" if active_platform == key else f"{icon} {text}"

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=btn_label("online", "🕹", "Onlayn o'ynash"),
                    callback_data=f"plat:online:{payload}",
                ),
                InlineKeyboardButton(
                    text=btn_label("all", "🌐", "Barchasi"),
                    callback_data=f"plat:all:{payload}",
                ),
            ],
            [
                InlineKeyboardButton(
                    text=btn_label("pc", "🖥", "PC (Steam)"),
                    callback_data=f"plat:pc:{payload}",
                ),
                InlineKeyboardButton(
                    text=btn_label("android", "🤖", "Android"),
                    callback_data=f"plat:android:{payload}",
                ),
            ],
            [
                InlineKeyboardButton(
                    text=btn_label("ios", "🍎", "iOS"),
                    callback_data=f"plat:ios:{payload}",
                ),
                InlineKeyboardButton(
                    text="📖 Yo'riqnoma",
                    callback_data="ui:help",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🤖 Gemini AI",
                    url="https://gemini.google.com",
                ),
            ],
        ]
    )


def _ddgs_search(query: str, max_results: int = 6) -> list[dict[str, str]]:
    clean_query = (
        f"{query} -site:youtube.com -site:youtu.be -site:instagram.com "
        f"-site:tiktok.com -site:facebook.com -site:reddit.com -site:x.com -site:twitter.com"
    )
    try:
        with DDGS() as ddgs:
            raw_results = list(
                ddgs.text(clean_query, region="wt-wt", max_results=max_results)
            )
    except Exception as exc:
        logging.warning("DDGS so'rov xatosi (%s): %s", clean_query, exc)
        return []

    return [
        item
        for item in raw_results
        if not _is_blocked_url((item.get("href") or "").strip())
    ]


def search_game_by_platform(
    game_name: str, platform: str = "all", max_results: int = 6
) -> tuple[list[dict[str, str]], bool]:
    """Avval DDGS bilan qidiradi; bloklangan domenlarni chiqarib tashlaydi."""
    expanded = expand_short_query(game_name)
    candidates = (
        [expanded] if expanded.lower() == game_name.lower() else [expanded, game_name]
    )

    queries: list[str] = []
    for candidate in candidates:
        if platform == "online":
            queries.append(f"{candidate} play online free browser game")
            queries.append(f"{candidate} cloud gaming OR online game")
        elif platform in PLATFORMS:
            _, _, site_filter = PLATFORMS[platform]
            queries.append(f"{candidate} {site_filter}")
            queries.append(f"{candidate} official site OR download")
        else:
            queries.append(f"{candidate} official site OR play online")

    collected: list[dict[str, str]] = []
    seen_urls: set[str] = set()

    for query in queries:
        for item in _ddgs_search(query, max_results=max_results + 5):
            href = (item.get("href") or "").strip()
            if _is_blocked_url(href) or href in seen_urls:
                continue
            seen_urls.add(href)
            collected.append(item)
            if len(collected) >= max_results:
                return collected, False

    if not collected:
        return build_direct_links(expanded, platform), True

    return collected, False


def format_results(
    game_name: str,
    label: str,
    icon: str,
    results: list[dict[str, str]],
    platform: str = "all",
    is_fallback: bool = False,
) -> str:
    expanded = expand_short_query(game_name)
    header_name = (
        f"{game_name} → {expanded}"
        if expanded.lower() != game_name.lower()
        else game_name
    )

    guide_note = ""
    if platform == "online":
        guide = find_game_guide(game_name)
        if guide and guide.get("online"):
            guide_note = f"\n🕹 <b>Eslatma:</b>\n<blockquote>{html.escape(guide['online'])}</blockquote>\n"

    link_lines: list[str] = []
    for idx, item in enumerate(results, start=1):
        title = (item.get("title") or "Havola").strip()
        href = (item.get("href") or "").strip()
        safe_title = html.escape(title)
        safe_href = html.escape(href, quote=True)
        link_lines.append(f'<b>{idx}.</b> <a href="{safe_href}">{safe_title}</a>')

    links_block = "\n".join(link_lines)
    guide_block = ""
    if is_fallback:
        guide_block = (
            "\n\n⚠️ <i>To'g'ridan-to'g'ri havola topilmadi, zaxira va onlayn havolalar:</i>\n"
            f"<blockquote>{build_download_guide(expanded, platform)}</blockquote>"
        )

    return (
        f"⚡️ <b>{BOT_NAME}</b> · {icon} <b>{html.escape(label)}</b>\n"
        f"🎮 <b>{html.escape(header_name)}</b>\n"
        f"{guide_note}\n"
        f"<blockquote>{links_block}</blockquote>"
        f"{guide_block}\n"
        f"<i>Onlayn o'ynash yoki platforma tanlash uchun pastdagi tugmalardan foydalaning.</i>"
    )


@router.inline_query()
async def handle_inline_query(inline_query: InlineQuery) -> None:
    raw_query = (inline_query.query or "").strip()
    if len(raw_query) < 2:
        await inline_query.answer(
            results=[],
            cache_time=1,
            is_personal=True,
            switch_pm_text=f"{BOT_NAME}: o'yin nomini yozing",
            switch_pm_parameter="help",
        )
        return

    try:
        search_results, _ = await asyncio.to_thread(
            search_game_by_platform, raw_query, "all", 6
        )
    except Exception:
        search_results = build_direct_links(expand_short_query(raw_query), "all")

    articles: list[InlineQueryResultArticle] = []
    safe_query = html.escape(raw_query)

    for item in search_results:
        href = (item.get("href") or "").strip()
        if _is_blocked_url(href):
            continue
        title = (item.get("title") or raw_query).strip() or raw_query
        safe_title = html.escape(title)
        safe_href = html.escape(href, quote=True)
        message_html = (
            f"⚡️ <b>{BOT_NAME}</b> · 🎮 <b>{safe_query}</b>\n"
            f'<blockquote>🔗 <a href="{safe_href}">{safe_title}</a></blockquote>'
        )
        articles.append(
            InlineQueryResultArticle(
                id=str(uuid.uuid4()),
                title=f"🎮 {title[:75]}",
                description=href[:100],
                url=href,
                input_message_content=InputTextMessageContent(
                    message_text=message_html,
                    parse_mode=ParseMode.HTML,
                    disable_web_page_preview=True,
                ),
            )
        )

    await inline_query.answer(results=articles, cache_time=30, is_personal=True)


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await message.answer(GUIDE_TEXT, disable_web_page_preview=True)


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(GUIDE_TEXT, disable_web_page_preview=True)


@router.callback_query(F.data == "ui:help")
async def handle_help_button(callback: CallbackQuery) -> None:
    await callback.answer()
    if isinstance(callback.message, Message):
        await callback.message.answer(GUIDE_TEXT, disable_web_page_preview=True)


@router.message(F.text)
async def handle_game_name(message: Message) -> None:
    game_name = (message.text or "").strip()
    if not game_name:
        await message.answer(
            f"⚡️ <b>{BOT_NAME}:</b> Iltimos, o'yin nomini yuboring. Yo'riqnoma uchun /help bosing."
        )
        return

    clean_name = game_name[:80]
    payload = register_query_token(clean_name)

    guide = find_game_guide(clean_name)
    if guide:
        await message.answer(
            format_game_guide(guide),
            disable_web_page_preview=True,
            reply_markup=build_platform_keyboard(payload),
        )
        return

    expanded = expand_short_query(clean_name)
    loading = await message.answer(
        f"⚡️ <b>{BOT_NAME}</b>\n\n"
        f"<blockquote>🔎 <b>{html.escape(expanded)}</b> qidirilmoqda...</blockquote>"
    )
    try:
        results, is_fallback = await asyncio.to_thread(
            search_game_by_platform, clean_name, "all", 6
        )
    except Exception as exc:
        logging.exception("Qidiruvda xatolik: %s", exc)
        results, is_fallback = build_direct_links(expanded, "all"), True

    text = format_results(
        clean_name,
        "Barcha manbalar",
        "🌐",
        results,
        platform="all",
        is_fallback=is_fallback,
    )
    await safe_edit_text(
        loading,
        text,
        reply_markup=build_platform_keyboard(payload, active_platform="all"),
    )


@router.callback_query(F.data.startswith("plat:"))
async def handle_platform_click(callback: CallbackQuery) -> None:
    data = callback.data or ""
    parts = data.split(":", maxsplit=2)
    if len(parts) != 3 or not isinstance(callback.message, Message):
        await callback.answer("Noto'g'ri tugma ma'lumoti.", show_alert=True)
        return

    _, platform, payload = parts
    game_name = resolve_query_token(payload)
    if not game_name:
        await callback.answer(
            "So'rov eskirgan. Iltimos, o'yin nomini qayta yuboring.", show_alert=True
        )
        return

    if platform in PLATFORMS:
        label, icon, _ = PLATFORMS[platform]
    else:
        platform = "all"
        label, icon = "Barcha manbalar", "🌐"

    await callback.answer(f"{icon} {label} bo'yicha qidirilmoqda...")
    await safe_edit_text(
        callback.message,
        f"⚡️ <b>{BOT_NAME}</b>\n\n"
        f"<blockquote>🔎 <b>{html.escape(game_name)}</b> ({icon} {html.escape(label)}) qidirilmoqda...</blockquote>",
    )

    try:
        results, is_fallback = await asyncio.to_thread(
            search_game_by_platform, game_name, platform, 6
        )
    except Exception as exc:
        logging.exception("Platforma qidiruvida xatolik: %s", exc)
        results, is_fallback = (
            build_direct_links(expand_short_query(game_name), platform),
            True,
        )

    text = format_results(
        game_name, label, icon, results, platform=platform, is_fallback=is_fallback
    )
    await safe_edit_text(
        callback.message,
        text,
        reply_markup=build_platform_keyboard(payload, active_platform=platform),
    )


async def main() -> None:
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError(
            "BOT_TOKEN topilmadi! .env fayl ichiga BOT_TOKEN=sizning_tokeningiz deb yozing."
        )

    bot = Bot(
        token=token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()
    dp.include_router(router)

    logging.info("%s ishga tushdi...", BOT_NAME)
    await dp.start_polling(bot)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    asyncio.run(main())