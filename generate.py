import json
import urllib.request
from urllib.parse import urlencode
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from PIL import Image, ImageDraw, ImageFont

# 和歌山県海南市周辺の座標 (Open-Meteo API)
params = urlencode({
    "latitude": 34.1553,
    "longitude": 135.2092,
    "current": "temperature_2m,weather_code",
    "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
    "timezone": "Asia/Tokyo",
    "forecast_days": 2,
})
WEATHER_URL = f"https://api.open-meteo.com/v1/forecast?{params}"

# NHK主要ニュース RSS
NEWS_RSS_URL = "https://news.web.nhk/n-data/conf/na/rss/cat0.xml"

WMO_CODES = {
    0: "快晴", 1: "晴れ", 2: "一部曇り", 3: "曇り",
    45: "霧", 48: "霧氷", 51: "小雨", 53: "霧雨", 55: "強い霧雨",
    61: "弱い雨", 63: "雨", 65: "強い雨", 71: "小雪", 73: "雪", 75: "大雪",
    80: "にわか雨", 81: "強いにわか雨", 82: "激しい雨", 95: "雷雨"
}


def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as res:
        return json.loads(res.read().decode("utf-8"))


def fetch_news(url, limit=5):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as res:
        xml_data = res.read()
    root = ET.fromstring(xml_data)
    items = []
    for item in root.findall(".//item")[:limit]:
        title = item.findtext("title", "").strip()
        if title:
            items.append(title)
    return items


def wrap_text(text, max_chars=23):
    lines = [text[i:i + max_chars] for i in range(0, len(text), max_chars)]
    if len(lines) > 2:
        lines = lines[:2]
        lines[1] = lines[1][:-1] + "…"
    return lines


def main():
    w = fetch_json(WEATHER_URL)
    news_list = fetch_news(NEWS_RSS_URL, limit=5)

    jst = timezone(timedelta(hours=9))
    now_str = datetime.now(jst).strftime("%Y/%m/%d (%a) %H:%M 更新")

    img = Image.new("L", (600, 800), 255)
    draw = ImageDraw.Draw(img)

    font_path = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
    f_small = ImageFont.truetype(font_path, 18)
    f_med = ImageFont.truetype(font_path, 24)
    f_large = ImageFont.truetype(font_path, 48)
    f_temp = ImageFont.truetype(font_path, 64)

    # ヘッダー（更新日時は右揃え）
    draw.text((24, 20), "和歌山・海南市 天気 & ニュース", font=f_med, fill=0)
    draw.text((576, 25), now_str, font=f_small, fill=60, anchor="ra")
    draw.line([(20, 60), (580, 60)], fill=0, width=3)

    # 天気情報
    cur = w["current"]
    daily = w["daily"]
    cur_weather = WMO_CODES.get(cur["weather_code"], "不明")
    cur_temp = f"{cur['temperature_2m']:.1f}°C"
    max_t = f"{daily['temperature_2m_max'][0]:.0f}°"
    min_t = f"{daily['temperature_2m_min'][0]:.0f}°"
    pop_val = daily["precipitation_probability_max"][0]
    pop = f"{pop_val}%" if pop_val is not None else "--%"
    tmr_weather = WMO_CODES.get(daily["weather_code"][1], "不明")
    tmr_max = f"{daily['temperature_2m_max'][1]:.0f}°"
    tmr_min = f"{daily['temperature_2m_min'][1]:.0f}°"

    draw.text((30, 80), cur_weather, font=f_large, fill=0)
    draw.text((576, 72), cur_temp, font=f_temp, fill=0, anchor="ra")
    draw.text((30, 155), f"今日: 最高 {max_t} / 最低 {min_t}   降水確率 {pop}", font=f_med, fill=0)
    draw.text((30, 195), f"明日: {tmr_weather}（最高 {tmr_max} / 最低 {tmr_min}）", font=f_med, fill=40)

    draw.line([(20, 245), (580, 245)], fill=0, width=3)

    # ニュース一覧
    draw.text((24, 260), "■ NHK 主要ニュース", font=f_med, fill=0)
    y = 305
    for title in news_list:
        lines = wrap_text(f"・{title}", max_chars=23)
        for line in lines:
            draw.text((24, y), line, font=f_med, fill=0)
            y += 32
        y += 14
        if y > 760:
            break

    img.save("dash.png", "PNG")


if __name__ == "__main__":
    main()
